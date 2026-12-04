"""Read processed 1D spectra and publish derived procnos in TopSpin 4.5."""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
from tempfile import mkdtemp
from uuid import uuid4

import numpy as np
from bruker.data.direct_io import NMRDataSetDirect
from bruker.data.nmr import PROCDATA, PROCDATA_IMAG

from baseline_py3 import LEGACY_NEGATIVE_CAP, airpls, msbc
from icoshift_py3 import align, ppm_to_legacy_points

PRESETS = {
    "iCOshift": dict(target="average2", max_shift="b", fill="edge"),
    "airPLS": dict(lam=1e10, order=2, wep=0.1, p=0.05, itermax=20),
    "MSBC": dict(lam=1e4, mu0=1e12, p=0.001),
}
SOURCE_FILES = ("proc", "procs", "1r", "1i")
AXIS_PARAMETERS = ("SI", "STSI", "STSR", "OFFSET", "SF", "SW_p", "AXLEFT", "AXRIGHT", "AXUNIT")
GRID_WARNING_FRACTION = 0.10


@dataclass
class Spectrum:
    path: Path
    axis: np.ndarray
    real: np.ndarray
    imaginary: np.ndarray | None
    fingerprint: dict
    metadata: dict


@dataclass(frozen=True)
class ProcessingGrid:
    axis: np.ndarray
    reference_start: int
    adjusted: bool
    difference: float


@dataclass
class Preview:
    source: list[Spectrum]
    method: str
    parameters: dict
    crop: slice
    ranges: tuple
    corrected: np.ndarray | tuple[np.ndarray, ...]
    baseline: np.ndarray | None
    shifts: np.ndarray | None
    processing_axis: np.ndarray
    grid_adjusted: bool

    def baseline_on_source(self, row):
        item = self.source[row]
        values = np.zeros_like(item.real)
        if self.grid_adjusted:
            section = _axis_slice(item.axis, self.processing_axis[-1], self.processing_axis[0])
            values[section] = _interpolate(item.axis[section], self.processing_axis, self.baseline[row])
        else:
            values[self.crop] = self.baseline[row]
        return values


class WritableDataset(NMRDataSetDirect):
    def _calculate_scale(self, data_vector):
        # Bruker API 2.0's normalization loop never exits on an all-zero vector.
        if not np.any(data_vector):
            return 0
        return super()._calculate_scale(data_vector)


def source_path(path):
    path = Path(path).resolve(strict=True)
    if (path.parent.name != "pdata" or not path.name.isdecimal()
            or not path.parent.parent.name.isdecimal() or not (path / "1r").is_file()):
        raise ValueError(f"Select a processed 1D procno folder: {path}")
    return path


def dataset_label(path):
    return f"{path.parents[2].name} / {path.parents[1].name} / {path.name}"


def series_candidates(folder, procno):
    folder = Path(folder)
    candidates = (path / "pdata" / str(procno) for path in folder.iterdir()
                  if path.is_dir() and path.name.isdecimal())
    return sorted((path for path in candidates if (path / "1r").is_file()),
                  key=lambda path: int(path.parent.parent.name))


def project_candidates(folder, expno, procno):
    """Find a fixed experiment and processing number across a project tree."""
    root = Path(folder).resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"Select a project folder: {root}")
    if expno < 1 or procno < 1:
        raise ValueError("Expno and procno must be positive integers")
    matches = set()
    for folder, directories, _ in os.walk(root):
        experiment = Path(folder)
        if not (experiment.name.isdecimal() and "pdata" in directories):
            continue
        directories.clear()
        if experiment.name != str(expno):
            continue
        candidate = experiment / "pdata" / str(procno)
        if candidate.resolve() == candidate and (candidate / "1r").is_file():
            matches.add(candidate)
    return sorted(matches, key=lambda path: (path.relative_to(root).as_posix().casefold(), path.as_posix()))


def show_series(top, paths):
    paths = list(paths)
    if not paths:
        raise ValueError("Select spectra to open in TopSpin")
    top.executeCommand("rew", args=[Path(paths[0]).as_posix()], wait=True)
    if len(paths) > 1:
        top.executeCommand(".md", args=["no_load"], wait=True)
        for path in paths[1:]:
            top.executeCommand("re", args=[Path(path).as_posix()], wait=True)


def _fingerprint(path):
    result = {}
    for name in SOURCE_FILES:
        file = path / name
        if file.is_file():
            with file.open("rb") as stream:
                result[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def _metadata(dataset):
    return dataset.getParameters([f"status {key}" for key in AXIS_PARAMETERS])


def load_series(top, paths):
    result = []
    seen = set()
    for value in paths:
        path = source_path(value)
        if path in seen:
            raise ValueError(f"Duplicate spectrum: {path}")
        seen.add(path)
        fingerprint = _fingerprint(path)
        dataset = NMRDataSetDirect(top, path.as_posix())
        if dataset.getProcDim() != 1:
            raise ValueError(f"Expected a processed 1D dataset: {path}")
        real = dataset.getDataArray(PROCDATA)
        axis = np.asarray(real.coords["F1"], dtype=float)
        values = np.asarray(real, dtype=float)
        imaginary = (np.asarray(dataset.getDataArray(PROCDATA_IMAG), dtype=float)
                     if (path / "1i").is_file() else None)
        if (axis.size < 3 or not np.isfinite(axis).all() or not np.all(np.diff(axis) < 0)
                or not np.isfinite(values).all()
                or (imaginary is not None and (imaginary.shape != values.shape or not np.isfinite(imaginary).all()))):
            raise ValueError(f"Expected a descending ppm axis and complete finite data: {path}")
        result.append(Spectrum(path, axis, values, imaginary, fingerprint, _metadata(dataset)))
        if _fingerprint(path) != fingerprint:
            raise ValueError(f"Source changed while reading: {path}")
    if not result:
        raise ValueError("Select at least one spectrum")
    return result


def _axis_slice(axis, lo, hi):
    start = axis.size - int(np.searchsorted(axis[::-1], hi, side="right"))
    stop = axis.size - int(np.searchsorted(axis[::-1], lo, side="left"))
    return slice(start, stop)


def _interpolate(target, axis, values):
    return np.interp(target, axis[::-1], values[::-1])


def processing_grid(source):
    """Use the first spectrum's sampled coordinates within the shared coverage."""
    reference = source[0].axis
    if all(item.axis.shape == reference.shape and np.allclose(item.axis, reference, rtol=0, atol=1e-9)
           for item in source[1:]):
        return ProcessingGrid(reference, 0, False, 0.0)
    lo = max(item.axis[-1] for item in source)
    hi = min(item.axis[0] for item in source)
    section = _axis_slice(reference, lo, hi)
    axis = reference[section]
    if axis.size < 3:
        raise ValueError("The spectra share fewer than three ppm points. Select a series with overlapping ppm coverage.")
    width = reference[0] - reference[-1]
    step = width / (reference.size - 1)
    difference = 1 - (hi - lo) / width
    for item in source:
        item_width = item.axis[0] - item.axis[-1]
        item_step = item_width / (item.axis.size - 1)
        difference = max(difference, abs(item_width / width - 1), abs(item_step / step - 1))
    return ProcessingGrid(axis, section.start, True, float(difference))


def _crop(axis, bounds):
    if bounds is None:
        return slice(0, axis.size)
    lo, hi = sorted(bounds)
    if not np.isfinite([lo, hi]).all() or lo < axis[-1] or hi > axis[0] or lo == hi:
        raise ValueError(f"Crop must be inside {axis[-1]:.6g} to {axis[0]:.6g} ppm")
    section = _axis_slice(axis, lo, hi)
    if section.stop - section.start < 3:
        raise ValueError("Crop must span at least three points")
    return section


def compute(source, method, ranges=(), crop_bounds=None, legacy_clip=True):
    if method not in PRESETS:
        raise ValueError(f"Unknown method: {method}")
    grid = processing_grid(source)
    axis = grid.axis
    if grid.adjusted and crop_bounds is not None and np.isfinite(crop_bounds).all():
        lo, hi = sorted(crop_bounds)
        crop_bounds = max(lo, axis[-1]), min(hi, axis[0])
    section = _crop(axis, crop_bounds)
    cropped_axis = axis[section]
    crop = slice(grid.reference_start + section.start, grid.reference_start + section.stop)
    matrix = np.stack([_interpolate(cropped_axis, item.axis, item.real) if grid.adjusted else item.real[crop]
                       for item in source])
    unprocessed = matrix
    params = PRESETS[method].copy()
    baseline = shifts = None
    selected = ()
    if method == "iCOshift":
        if len(source) < 2:
            raise ValueError("Select two or more spectra for alignment")
        selected = tuple(sorted((tuple(sorted(window, reverse=True)) for window in ranges), reverse=True))
        if not selected:
            raise ValueError("Draw at least one alignment range on the ppm plot")
        if grid.adjusted and np.isfinite(selected).all():
            if any(hi <= cropped_axis[-1] or lo >= cropped_axis[0] for hi, lo in selected):
                raise ValueError("Every alignment range must overlap the shared processing crop")
            selected = tuple((min(hi, cropped_axis[0]), max(lo, cropped_axis[-1])) for hi, lo in selected)
        if not np.isfinite(selected).all() or any(hi > cropped_axis[0] or lo < cropped_axis[-1]
                                                   for hi, lo in selected):
            raise ValueError("Every alignment range must lie inside the sampled processing crop")
        points = ppm_to_legacy_points(selected, cropped_axis.size, cropped_axis[0], cropped_axis[-1])
        if np.any(points[:, 1] - points[:, 0] < 10):
            raise ValueError("Each alignment range must span at least 11 sampled points")
        if np.any(points[:-1, 1] >= points[1:, 0]):
            raise ValueError("Alignment ranges must not overlap or share a sampled point")
        result = align(matrix, intervals=points.ravel(), **params)
        patched, shifts = result.spectra, result.shifts
        params["intervals_one_based"] = points.tolist()
    else:
        params["negative_cap"] = LEGACY_NEGATIVE_CAP if legacy_clip else None
        if legacy_clip:
            matrix = np.maximum(matrix, LEGACY_NEGATIVE_CAP)
        if method == "airPLS":
            workers = min(12, os.cpu_count() or 1)
            result = airpls(matrix, workers=workers, **PRESETS[method])
        else:
            result = msbc(matrix, **PRESETS[method])
        patched, baseline = result.corrected, result.baseline
    if grid.adjusted:
        params["ppm_grid"] = {"interpolation": "linear", "reference": source[0].path.as_posix(),
                              "high_ppm": float(cropped_axis[0]), "low_ppm": float(cropped_axis[-1]),
                              "points": int(cropped_axis.size), "relative_difference": grid.difference}
        intervals = [(start - 1, stop) for start, stop in points] if method == "iCOshift" else [(0, cropped_axis.size)]
        corrected = []
        for row, item in enumerate(source):
            values = item.real.copy()
            for index, (start, stop) in enumerate(intervals):
                target = cropped_axis[start:stop]
                lo, hi = target[-1], target[0]
                if method == "iCOshift":
                    high, low = selected[index]
                    lo, hi = max(lo, low), min(hi, high)
                native = _axis_slice(item.axis, lo, hi)
                # Map the change only. Unchanged peaks and points beyond the fit retain their original data.
                delta = patched[row, start:stop] - unprocessed[row, start:stop]
                values[native] += _interpolate(item.axis[native], target, delta)
            corrected.append(values)
        corrected = np.stack(corrected) if len({row.size for row in corrected}) == 1 else tuple(corrected)
    else:
        corrected = np.stack([item.real for item in source])
        corrected[:, crop] = patched
    if any(not np.isfinite(row).all() for row in corrected) or (baseline is not None and not np.isfinite(baseline).all()):
        raise ValueError("The result contains nonfinite values and cannot be written to TopSpin 4.5")
    return Preview(source, method, params, crop, selected, corrected, baseline, shifts, cropped_axis, grid.adjusted)


def _verify(dataset, item, values, imag):
    real = dataset.getDataArray(PROCDATA)
    np.testing.assert_allclose(real.coords["F1"], item.axis, atol=1e-9, rtol=0)
    if _metadata(dataset) != item.metadata:
        raise ValueError("The derived processing axis metadata changed")
    lsb = 2.0 ** int(dataset.getPar("status NC_proc"))
    np.testing.assert_allclose(real.values, values, atol=lsb, rtol=0)
    if imag is not None:
        np.testing.assert_allclose(dataset.getDataArray(PROCDATA_IMAG).values, imag, atol=lsb, rtol=0)
    return lsb


def _output_parent(root, source):
    experiment = source.parents[1]
    target = root / experiment.parent.name / experiment.name
    if target.resolve() != target or (target / "pdata").resolve() != target / "pdata":
        raise ValueError(f"Output experiment contains a redirected path: {target}")
    if target == experiment or root.is_relative_to(experiment):
        raise ValueError(f"Choose an output root separate from the source experiment: {experiment}")
    return target / "pdata"


def _check_output_experiment(target, source):
    marker = target / "chemometrics-source.json"
    if (not marker.is_file() or marker.is_symlink()
            or json.loads(marker.read_text(encoding="utf-8"))["source_experiment"] != source.as_posix()):
        raise FileExistsError(f"Output experiment already belongs to another dataset: {target}")


def _prepare_output_experiment(target, source):
    if target.exists():
        _check_output_experiment(target, source)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.parent.resolve() != target.parent:
        raise ValueError(f"Output dataset folder was redirected: {target.parent}")
    stage = Path(mkdtemp(prefix=".chemometrics-", dir=target.parent))
    try:
        for name in ("acqu", "acqus"):
            if (source / name).is_file():
                shutil.copyfile(source / name, stage / name)
        (stage / "pdata").mkdir()
        (stage / "chemometrics-source.json").write_text(
            json.dumps({"source_experiment": source.as_posix()}) + "\n", encoding="utf-8")
        try:
            stage.rename(target)
        except OSError:
            if not target.is_dir():
                raise
            _check_output_experiment(target, source)
    finally:
        if stage.exists() and not stage.is_symlink() and stage.resolve() == stage:
            shutil.rmtree(stage)


def publish(top, preview, procno, *, output_root=None, include_baseline=False):
    """Stage and verify derived procnos beside the inputs or under an explicit root."""
    if not isinstance(procno, int) or not 1 <= procno <= 99999 - int(include_baseline):
        raise ValueError("Output procno is outside the allowed range")
    if include_baseline and preview.baseline is None:
        raise ValueError("Baseline estimates are available for airPLS and MSBC")
    root = None
    if output_root:
        root = Path(output_root).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f"Output root must be an existing directory: {root}")
    outputs = []
    parents = {}
    for row, item in enumerate(preview.source):
        parent = item.path.parent if root is None else _output_parent(root, item.path)
        experiment = item.path.parents[1]
        if parents.setdefault(parent, experiment) != experiment:
            raise ValueError(f"Two source experiments map to the same output folder: {parent}")
        if _fingerprint(item.path) != item.fingerprint:
            raise ValueError(f"Source changed after preview; reload the series: {item.path}")
        outputs.append((item, parent / str(procno), "corrected", preview.corrected[row], item.imaginary))
        if include_baseline:
            outputs.append((item, parent / str(procno + 1), "baseline", preview.baseline_on_source(row), None))
    destinations = [destination for _, destination, *_ in outputs]
    if len(set(destinations)) != len(destinations):
        raise ValueError("Multiple inputs target the same output procno")
    for destination in destinations:
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"Output already exists: {destination}")
    if root is not None:
        for parent, experiment in parents.items():
            if parent.parent.exists():
                _check_output_experiment(parent.parent, experiment)
        for parent, experiment in parents.items():
            _prepare_output_experiment(parent.parent, experiment)

    job = uuid4().hex
    staged = []
    promoted = []
    result = []
    try:
        for item, final, role, values, imag in outputs:
            parent = final.parent
            if parent.resolve() != parent or not parent.is_dir():
                raise ValueError(f"Output pdata directory is missing or redirected: {parent}")
            for stage_no in range(99999, 99000, -1):
                stage = parent / str(stage_no)
                if stage in destinations:
                    continue
                try:
                    stage.mkdir()
                except FileExistsError:
                    continue
                break
            else:
                raise ValueError(f"No staging procno available under {parent}")
            staged.append((stage, final))
            for name in SOURCE_FILES:
                if name in item.fingerprint:
                    shutil.copyfile(item.path / name, stage / name)
            writer = WritableDataset(top, stage.as_posix())
            writer.setDataVector(PROCDATA, values, imag_part=imag)
            _verify(NMRDataSetDirect(top, stage.as_posix()), item, values, imag)
            crop = preview.crop
            if preview.grid_adjusted:
                crop = _axis_slice(item.axis, preview.processing_axis[-1], preview.processing_axis[0])
            metadata = {
                "job": job, "source": item.path.as_posix(), "source_sha256": item.fingerprint,
                "method": preview.method, "product": role, "parameters": preview.parameters,
                "ranges_ppm": preview.ranges, "crop_points_zero_based_half_open": [crop.start, crop.stop],
            }
            if role == "corrected" and preview.shifts is not None:
                row = next(i for i, value in enumerate(preview.source) if value is item)
                metadata["shifts_points"] = preview.shifts[row].tolist()
            (stage / "title").write_text(f"{preview.method} {role} from procno {item.path.name}\n", encoding="utf-8")
            (stage / "chemometrics.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        for item in preview.source:
            if _fingerprint(item.path) != item.fingerprint:
                raise ValueError(f"Source changed during staging: {item.path}")
        for (stage, final), (item, _, role, values, imag) in zip(staged, outputs):
            if final.exists() or final.is_symlink():
                raise FileExistsError(f"Output appeared during staging: {final}")
            stage.rename(final)  # Windows rename fails if the destination exists.
            promoted.append(final)
            lsb = _verify(NMRDataSetDirect(top, final.as_posix()), item, values, imag)
            result.append({"path": final.as_posix(), "role": role, "output_lsb": lsb})
    except Exception as error:
        leftovers = []
        for folder in [path for path, final in staged if final not in promoted] + promoted:
            try:
                if not folder.exists():
                    continue
                if folder.resolve() != folder or folder.parent not in parents:
                    raise ValueError("Directory no longer belongs to an output experiment")
                if folder in promoted and json.loads((folder / "chemometrics.json").read_text())["job"] != job:
                    raise ValueError("Output no longer belongs to this job")
                shutil.rmtree(folder)
            except Exception:
                leftovers.append(str(folder))
        if leftovers:
            raise RuntimeError(f"{error}; could not remove job outputs: {', '.join(leftovers)}") from error
        raise
    return result
