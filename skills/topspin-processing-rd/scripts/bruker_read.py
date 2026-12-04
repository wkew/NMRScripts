"""Minimal, dependency-light reader for saved Bruker NMR datasets.

Implements the rules in ../references/bruker-data-facts.md:
JCAMP-DX parameters with arrays, validated raw record sizes, int32 or
float64 storage in either byte order, NC/NC_proc scaling, tiled (XDIM)
processed nD data, the processed ppm axis and the NUS schedule.

It does not apply the digital-filter group delay, phase, or any processing.
Compare its output with TopSpin before trusting it for a new layout.

Requires CPython 3.9+ and numpy. It does not run under TopSpin's Jython.

    python bruker_read.py <data-root>/<name>/<expno>/pdata/<procno>
"""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

import numpy as np

RECORD_BLOCK = 1024
_FIELD = re.compile(r"^##(\$?)([^=]+)=\s*(.*)$")
_ARRAY = re.compile(r"^\(\s*0\s*\.\.\s*(\d+)\s*\)$")


def _value(text: str):
    text = text.strip()
    if text.startswith("<") and text.endswith(">"):
        return text[1:-1]
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def read_jcamp(path) -> dict:
    """Return the ``##$`` parameters of a JCAMP-DX parameter file.

    Arrays declared as ``(0..n)`` are returned as lists of n + 1 values.
    """
    params: dict = {}
    key = None
    pending: list[str] = []
    expected = 0

    def finish():
        nonlocal key, pending
        if key is not None:
            joined = " ".join(pending)
            tokens = re.findall(r"<[^>]*>|\S+", joined)
            params[key] = [_value(t) for t in tokens][:expected]
        key, pending = None, []

    for raw in Path(path).read_text(encoding="latin-1").splitlines():
        line = raw.split("$$", 1)[0].rstrip() if not raw.startswith("$$") else ""
        match = _FIELD.match(line)
        if match:
            finish()
            vendor, name, rest = match.groups()
            if not vendor:
                continue
            array = _ARRAY.match(rest.strip())
            if array:
                key, expected = name, int(array.group(1)) + 1
            else:
                params[name] = _value(rest)
        elif key is not None and line:
            pending.append(line)
    finish()
    return params


def _dtype(type_code: int, byte_order: int) -> np.dtype:
    if byte_order not in (0, 1):
        raise ValueError(f"Unsupported byte order code {byte_order}")
    endian = "<" if byte_order == 0 else ">"
    if int(type_code) == 0:
        return np.dtype(endian + "i4")
    if int(type_code) == 2:
        return np.dtype(endian + "f8")
    raise ValueError(f"Unsupported data type code {type_code}")


def _experiment(path) -> Path:
    path = Path(path)
    if path.parent.name == "pdata":
        return path.parent.parent
    return path


def read_raw(expdir, *, padded: bool = True) -> np.ndarray:
    """Read a complete fid or ser as (records, samples).

    Use padded=False only when the source is known to store unpadded records.
    Real modes return float64, and interleaved modes return complex128.
    """
    expdir = _experiment(expdir)
    acqus = read_jcamp(expdir / "acqus")
    data_file = expdir / ("ser" if (expdir / "ser").exists() else "fid")
    dtype = _dtype(acqus["DTYPA"], acqus["BYTORDA"])
    mode = acqus.get("AQ_mod")
    if mode not in (0, 1, 2, 3):
        raise ValueError(f"Unsupported or missing direct AQ_mod: {mode}")
    complex_data = mode in (1, 3)
    td = acqus.get("TD")
    if not isinstance(td, int) or td <= 0 or (complex_data and td % 2):
        raise ValueError(f"Invalid TD={td} for direct AQ_mod={mode}")

    indirect_dims = acqus.get("PARMODE")
    if not isinstance(indirect_dims, int) or indirect_dims < 0:
        raise ValueError(f"Unsupported or missing PARMODE: {indirect_dims}")
    if (data_file.name == "ser") != (indirect_dims > 0):
        raise ValueError(f"{data_file.name} does not match PARMODE={indirect_dims}")
    records = 1
    for axis in range(2, indirect_dims + 2):
        header = expdir / f"acqu{axis}s"
        if not header.is_file():
            raise ValueError(f"{data_file.name} requires status header {header.name}")
        axis_td = read_jcamp(header).get("TD", 0)
        if not isinstance(axis_td, int) or axis_td <= 0:
            raise ValueError(f"{header.name} requires a positive integer TD")
        records *= axis_td

    record_bytes = td * dtype.itemsize
    stride = record_bytes + (-record_bytes % RECORD_BLOCK) if padded else record_bytes
    expected_bytes = records * stride
    actual_bytes = data_file.stat().st_size
    if actual_bytes != expected_bytes:
        raise ValueError(
            f"{data_file.name} size {actual_bytes} does not match expected "
            f"{expected_bytes} bytes ({records} records x {stride} bytes)"
        )
    payload = data_file.read_bytes()
    if len(payload) != expected_bytes:
        raise ValueError(f"{data_file.name} changed size during read")
    rows = np.frombuffer(payload, dtype=np.uint8).reshape(records, stride)[:, :record_bytes]
    values = rows.copy().view(dtype).astype(np.float64)
    if acqus["DTYPA"] == 0:
        values *= 2.0 ** int(acqus.get("NC", 0))
    if complex_data:
        return values[:, 0::2] + 1j * values[:, 1::2]
    return values


def _proc_files(procdir: Path, ndim: int) -> list[Path]:
    """Status processing files ordered F1, F2, ... Fn (Fn is the acquisition axis)."""
    names = ["procs"] + [f"proc{i}s" for i in range(2, ndim + 1)]
    return [procdir / name for name in reversed(names)]


def read_processed(procdir, component: str | None = None) -> np.ndarray:
    """Return a processed component scaled by NC_proc, shape (SI_F1, ..., SI_Fn)."""
    procdir = Path(procdir)
    if component is None:
        component = next(name for name in ("3rrr", "2rr", "1r") if (procdir / name).exists())
    ndim = int(component[0])
    procs = [read_jcamp(p) for p in _proc_files(procdir, ndim)]
    acquisition = procs[-1]
    dtype = _dtype(acquisition["DTYPP"], acquisition["BYTORDP"])
    sizes = [int(p["SI"]) for p in procs]
    values = np.fromfile(procdir / component, dtype=dtype).astype(np.float64)
    if values.size != math.prod(sizes):
        raise ValueError(f"{component} holds {values.size} points; SI values give {math.prod(sizes)}")
    if int(acquisition["DTYPP"]) == 0:
        values *= 2.0 ** int(acquisition["NC_proc"])
    if ndim == 1:
        return values
    tiles = [int(p.get("XDIM", 0)) or size for p, size in zip(procs, sizes)]
    if any(size % tile for size, tile in zip(sizes, tiles)):
        raise ValueError(f"XDIM {tiles} does not divide SI {sizes}")
    counts = [size // tile for size, tile in zip(sizes, tiles)]
    blocked = values.reshape(*counts, *tiles)
    order = [axis for pair in zip(range(ndim), range(ndim, 2 * ndim)) for axis in pair]
    return blocked.transpose(order).reshape(sizes)


def ppm_axis(procdir, dimension: int = 0) -> np.ndarray:
    """Return the axis of one processed dimension, left to right.

    ``dimension`` counts outward from the acquisition axis: 0 = procs, 1 = proc2s, ...
    Returns AXLEFT..AXRIGHT when those differ, as for non-ppm axes.
    """
    name = "procs" if dimension == 0 else f"proc{dimension + 1}s"
    p = read_jcamp(Path(procdir) / name)
    size = int(p["SI"])
    left, right = float(p.get("AXLEFT", 0)), float(p.get("AXRIGHT", 0))
    if left == right:
        left = float(p["OFFSET"])
        right = left - float(p["SW_p"]) / float(p["SF"])
    return np.linspace(left, right, size, endpoint=False)


def read_nuslist(expdir) -> np.ndarray | None:
    """Return the ordered NUS schedule (one row per sampled increment) or None."""
    path = _experiment(expdir) / "nuslist"
    if not path.exists():
        return None
    rows = [line.split() for line in path.read_text().splitlines() if line.strip()]
    return np.array(rows, dtype=int)


def summary(procdir) -> str:
    procdir = Path(procdir)
    expdir = _experiment(procdir)
    acqus = read_jcamp(expdir / "acqus")
    lines = [f"experiment: {expdir}"]
    raw = read_raw(expdir)
    lines.append(f"raw: {raw.shape[0]} record(s) x {raw.shape[1]} complex, DTYPA={acqus['DTYPA']}, "
                 f"GRPDLY={acqus.get('GRPDLY')} (not applied), DSPFVS={acqus.get('DSPFVS')}")
    schedule = read_nuslist(expdir)
    if schedule is not None:
        lines.append(f"nuslist: {len(schedule)} increment(s), max {schedule.max(axis=0).tolist()}")
    if not any((procdir / name).exists() for name in ("1r", "2rr", "3rrr")):
        lines.append("processed: none")
    else:
        spectrum = read_processed(procdir)
        axis = ppm_axis(procdir)
        lines.append(f"processed: shape {spectrum.shape}, F{spectrum.ndim} axis {axis[0]:.4f} .. {axis[-1]:.4f}, "
                     f"max |value| {np.abs(spectrum).max():.6g}")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(summary(sys.argv[1]))
