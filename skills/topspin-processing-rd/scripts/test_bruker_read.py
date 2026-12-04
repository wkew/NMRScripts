"""Tests for bruker_read.py. Run with: python -m pytest -q

Synthetic fixtures are always used. If a TopSpin installation with examdata
is present (TOPSPIN_HOME or C:/Bruker/TopSpin4.5.0), its datasets are also read.
"""

import os
from pathlib import Path

import numpy as np
import pytest

import bruker_read as br


def write_params(path: Path, params: dict) -> None:
    lines = ["##TITLE= Parameter file", "##JCAMPDX= 5.0", "$$ synthetic fixture"]
    for key, value in params.items():
        if isinstance(value, list):
            lines.append(f"##${key}= (0..{len(value) - 1})")
            lines.append(" ".join(str(v) for v in value))
        elif isinstance(value, str):
            lines.append(f"##${key}= <{value}>")
        else:
            lines.append(f"##${key}= {value}")
    lines.append("##END=")
    path.write_text("\n".join(lines) + "\n", encoding="latin-1")


def padded_records(values: np.ndarray, dtype: str) -> bytes:
    """Interleave complex rows and pad each record to 1024 bytes, as TopSpin stores them."""
    out = b""
    for row in np.atleast_2d(values):
        inter = np.empty(row.size * 2)
        inter[0::2], inter[1::2] = row.real, row.imag
        data = inter.astype(dtype).tobytes()
        out += data + b"\0" * (-len(data) % 1024)
    return out


def test_jcamp_arrays_strings_and_comments(tmp_path):
    path = tmp_path / "acqus"
    path.write_text(
        "##TITLE= x\n##$TD= 6 $$ trailing comment\n##$PULPROG= <zg30>\n"
        "##$P= (0..3)\n0 10.5\n2 3\n##$GPNAM= (0..1)\n<sine.100> <sine 2>\n##$SFO1= 400.13\n##END=\n",
        encoding="latin-1",
    )
    p = br.read_jcamp(path)
    assert p["TD"] == 6 and p["PULPROG"] == "zg30" and p["SFO1"] == 400.13
    assert p["P"] == [0, 10.5, 2, 3]
    assert p["GPNAM"] == ["sine.100", "sine 2"]
    assert "TITLE" not in p


@pytest.mark.parametrize("dtype_code,byte_order,dtype", [(0, 0, "<i4"), (0, 1, ">i4"), (2, 0, "<f8"), (2, 1, ">f8")])
def test_raw_records_remove_padding_and_scale(tmp_path, dtype_code, byte_order, dtype):
    # TD=6 points: 24 or 48 bytes per record, far from the 1024-byte boundary.
    rows = np.array([[1 + 2j, -3 + 4j, 5 - 6j], [7 + 0j, 0 - 8j, -9 + 1j]])
    write_params(tmp_path / "acqus", {"TD": 6, "DTYPA": dtype_code, "BYTORDA": byte_order,
                                       "NC": 2, "AQ_mod": 3, "PARMODE": 1})
    write_params(tmp_path / "acqu2s", {"TD": len(rows)})
    (tmp_path / "ser").write_bytes(padded_records(rows, dtype))
    raw = br.read_raw(tmp_path)
    scale = 4.0 if dtype_code == 0 else 1.0
    np.testing.assert_array_equal(raw, rows * scale)


@pytest.mark.parametrize("mode", [0, 2])
def test_raw_real_only_preserves_each_scalar(tmp_path, mode):
    write_params(tmp_path / "acqus", {"TD": 3, "DTYPA": 0, "BYTORDA": 0,
                                       "NC": 1, "AQ_mod": mode, "PARMODE": 0})
    (tmp_path / "fid").write_bytes(np.array([1, 2, 3], dtype="<i4").tobytes() + bytes(1012))
    raw = br.read_raw(tmp_path)
    assert raw.dtype == np.float64
    np.testing.assert_array_equal(raw, [[2, 4, 6]])


def test_raw_rejects_inconsistent_file_size(tmp_path):
    write_params(tmp_path / "acqus", {"TD": 6, "DTYPA": 0, "BYTORDA": 0,
                                       "NC": 0, "AQ_mod": 3, "PARMODE": 0})
    (tmp_path / "fid").write_bytes(bytes(1000))
    with pytest.raises(ValueError, match="does not match expected 1024 bytes"):
        br.read_raw(tmp_path)


def test_raw_rejects_missing_direct_mode(tmp_path):
    write_params(tmp_path / "acqus", {"TD": 4, "DTYPA": 0, "BYTORDA": 0, "PARMODE": 0})
    (tmp_path / "fid").write_bytes(bytes(1024))
    with pytest.raises(ValueError, match="missing direct AQ_mod"):
        br.read_raw(tmp_path)


def test_raw_multidimensional_records_use_all_indirect_headers(tmp_path):
    write_params(tmp_path / "acqus", {"TD": 4, "DTYPA": 0, "BYTORDA": 0,
                                       "AQ_mod": 1, "PARMODE": 2})
    write_params(tmp_path / "acqu2s", {"TD": 2})
    write_params(tmp_path / "acqu3s", {"TD": 128})
    rows = np.arange(512).reshape(256, 2) * (1 - 2j)
    ser = tmp_path / "ser"
    padded = padded_records(rows, "<i4")
    ser.write_bytes(padded)
    np.testing.assert_array_equal(br.read_raw(tmp_path), rows)

    # Four padded rows have the same size as all 256 rows without padding.
    ser.write_bytes(padded[:4096])
    with pytest.raises(ValueError, match="256 records x 1024 bytes"):
        br.read_raw(tmp_path)

    unpadded = np.column_stack((rows[:, 0].real, rows[:, 0].imag,
                                rows[:, 1].real, rows[:, 1].imag))
    ser.write_bytes(unpadded.astype("<i4").tobytes())
    np.testing.assert_array_equal(br.read_raw(tmp_path, padded=False), rows)


def tile(matrix: np.ndarray, xdim: tuple) -> np.ndarray:
    """Store a 2D matrix in TopSpin's submatrix order (independent of the reader's reshape)."""
    out = []
    (s1, s2), (x1, x2) = matrix.shape, xdim
    for t1 in range(s1 // x1):
        for t2 in range(s2 // x2):
            for r in range(x1):
                for c in range(x2):
                    out.append(matrix[t1 * x1 + r, t2 * x2 + c])
    return np.array(out)


def make_2d(tmp_path, matrix, xdim, nc=3):
    proc = tmp_path / "pdata" / "1"
    proc.mkdir(parents=True)
    common = {"DTYPP": 0, "BYTORDP": 0, "NC_proc": nc, "AXLEFT": 0, "AXRIGHT": 0}
    write_params(proc / "procs", {**common, "SI": matrix.shape[1], "XDIM": xdim[1],
                                  "OFFSET": 10.0, "SW_p": 4000.0, "SF": 400.0})
    write_params(proc / "proc2s", {**common, "SI": matrix.shape[0], "XDIM": xdim[0],
                                   "OFFSET": 150.0, "SW_p": 16000.0, "SF": 100.0})
    tile(matrix, xdim).astype("<i4").tofile(proc / "2rr")
    return proc


def test_processed_2d_reassembles_tiles_and_scales(tmp_path):
    matrix = np.arange(8 * 12).reshape(8, 12) - 40
    proc = make_2d(tmp_path, matrix, xdim=(4, 3))
    np.testing.assert_array_equal(br.read_processed(proc), matrix * 8.0)


def test_ppm_axes_follow_offset_sw_and_sf(tmp_path):
    proc = make_2d(tmp_path, np.zeros((8, 12), dtype=int), xdim=(8, 12))
    f2, f1 = br.ppm_axis(proc, 0), br.ppm_axis(proc, 1)
    assert f2[0] == 10.0 and np.isclose(f2[1] - f2[0], -10.0 / 12)
    assert f1[0] == 150.0 and np.isclose(f1[-1], 150.0 - 160.0 * 7 / 8)


def test_axis_uses_axleft_when_set(tmp_path):
    write_params(tmp_path / "procs", {"SI": 4, "OFFSET": 1.0, "SW_p": 1.0, "SF": 1.0,
                                      "AXLEFT": 2.0, "AXRIGHT": 10.0, "AXUNIT": "m^2/s"})
    np.testing.assert_allclose(br.ppm_axis(tmp_path), [2, 4, 6, 8])


def test_nuslist_keeps_acquisition_order(tmp_path):
    (tmp_path / "nuslist").write_text("0\n260\n93\n")
    np.testing.assert_array_equal(br.read_nuslist(tmp_path).ravel(), [0, 260, 93])
    assert br.read_nuslist(tmp_path / "missing") is None


EXAMDATA = Path(os.environ.get("TOPSPIN_HOME", "C:/Bruker/TopSpin4.5.0")) / "examdata"


@pytest.mark.skipif(not (EXAMDATA / "Cyclosporine" / "211").exists(), reason="TopSpin examdata not installed")
def test_shipped_nus_and_padded_fid():
    nus = EXAMDATA / "Cyclosporine" / "211"
    assert br.read_raw(nus).shape == (256, 1024)
    assert len(br.read_nuslist(nus)) == 128
    # TD=24948 int32 is not a multiple of 1024 bytes, so the record is padded.
    assert br.read_raw(EXAMDATA / "exam_DNMR_Me2NCOMe" / "10").shape == (1, 12474)


@pytest.mark.skipif(not (EXAMDATA / "exam_CMCse_1" / "3" / "pdata" / "1" / "2rr").exists(),
                    reason="processed TopSpin examdata not installed")
def test_shipped_2d_reads_with_axes():
    # The shipped 2D spectra are stored as a single tile (XDIM == SI), so this checks
    # shape, scaling and axes only. Multi-tile reassembly is covered by the synthetic test.
    proc = EXAMDATA / "exam_CMCse_1" / "3" / "pdata" / "1"
    spectrum = br.read_processed(proc)
    assert spectrum.shape == (len(br.ppm_axis(proc, 1)), len(br.ppm_axis(proc, 0))) == (1024, 1024)
    assert np.isfinite(spectrum).all() and np.abs(spectrum).max() > 0
