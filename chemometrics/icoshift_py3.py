"""iCOshift Python 3 port of Boris Mitrovic's archived Octave adaptation.

iCOshift is credited to Francesco Savorani and Giorgio Tomasi, with
COshift contributions from Frans van den Berg. Research copy pending
distribution review. Positive shifts move a peak left. Interval tables
use the original one-based, inclusive indices.
"""

from dataclasses import dataclass
from numbers import Real
import re
import warnings

import numpy as np
from scipy.fft import irfft, rfft


@dataclass(frozen=True)
class Alignment:
    spectra: np.ndarray
    intervals: np.ndarray
    shifts: np.ndarray
    target: np.ndarray


def _round(values):
    return np.copysign(np.floor(np.abs(values) + 0.5), values).astype(np.intp)


def ppm_to_legacy_points(ppm, points, first_ppm, last_ppm):
    """Map the legacy wrapper's descending crop bounds to one-based points."""
    ppm = np.asarray(ppm, dtype=np.float64)
    if points < 2 or not np.isfinite(ppm).all() or not first_ppm > last_ppm:
        raise ValueError("Expected finite ppm and a descending crop with at least two points")
    return _round((first_ppm - ppm) / (first_ppm - last_ppm) * (points - 1) + 1)


def _scale_indices(values, scale):
    descending = scale[0] > scale[1]
    ordered = scale[::-1] if descending else scale
    values = np.asarray(values, dtype=float)
    precision = abs(np.diff(scale).min())
    if (not np.isfinite(values).all() or np.any(values <= ordered[0] - precision)
            or np.any(values >= ordered[-1] + precision)):
        raise ValueError("Interval is outside the scale")
    values = np.clip(values, ordered[0], ordered[-1])
    right = np.clip(np.searchsorted(ordered, values, side="right"), 1, scale.size - 1)
    left = right - 1
    indices = np.where(ordered[right] - values < values - ordered[left], right, left)
    return scale.size - 1 - indices if descending else indices


def _scale_delta(width, scale):
    if width <= 0:
        raise ValueError("Scale widths must be positive")
    if scale[0] < scale[-1]:
        return int(_scale_indices(scale[0] + width, scale))
    return scale.size - int(_scale_indices(scale[-1] + width, scale))


def _spans(mode, scale, scale_units):
    points = scale.size
    if isinstance(mode, str):
        if mode.lower() == "whole":
            return [(0, points)], False
        window = re.fullmatch(r"(-?(?:\d+(?:\.\d*)?|\.\d+))-(-?(?:\d+(?:\.\d*)?|\.\d+))", mode)
        if window:
            first, last = sorted(_scale_indices([float(x) for x in window.groups()], scale))
            return [(int(first), int(last) + 1)], True
        width = float(mode)
        width = _scale_delta(width, scale) if scale_units else int(_round(width))
        if width < 1:
            raise ValueError("Interval width must be positive")
        return [(start, min(start + width, points)) for start in range(0, points, width)], False
    if isinstance(mode, Real):
        count = int(mode)
        if count != mode or not 1 <= count <= points:
            raise ValueError("Interval count must be a positive integer within the data width")
        width, extra = divmod(points, count)
        starts = [i * width + min(i, extra) for i in range(count)]
        # Numeric counts share an endpoint between adjacent intervals.
        return [(start, min(stop + 1, points)) for start, stop in zip(starts, starts[1:] + [points])], False

    endpoints = np.asarray(mode, dtype=float)
    if endpoints.ndim != 1 or endpoints.size < 2 or not np.isfinite(endpoints).all():
        raise ValueError("Expected endpoint pairs or consecutive reference points")
    consecutive = np.all(np.diff(endpoints) == 1) and np.all(endpoints == np.trunc(endpoints))
    if consecutive:
        pairs = np.array([[endpoints[0] - 1, endpoints[-1] - 1]])
    else:
        if endpoints.size % 2:
            raise ValueError("An interval needs two endpoints")
        pairs = endpoints.reshape(-1, 2)
        if scale_units:
            pairs = _scale_indices(pairs, scale)
            if scale[0] > scale[-1] and np.any(pairs[:, 0] > pairs[:, 1]):
                pairs = pairs[:, ::-1]
        else:
            pairs = pairs - 1
    if (np.any(pairs != np.trunc(pairs)) or np.any(pairs < 0)
            or np.any(pairs >= points) or np.any(pairs[:, 0] > pairs[:, 1])):
        raise ValueError("Intervals must have ordered integer endpoints inside the spectrum")
    return [(int(first), int(last) + 1) for first, last in pairs], bool(consecutive)


def _finite_runs(missing):
    edges = np.flatnonzero(np.diff(np.r_[False, ~missing, False]))
    return list(zip(edges[::2], edges[1::2]))


def _missing_spans(rows, target, segments):
    target_mask = np.isnan(target)
    samples_mask = np.isnan(rows)
    mask = np.vstack((target_mask, samples_mask))
    excluded = mask.any(axis=0) if np.all(samples_mask == target_mask) else mask.all(axis=0)
    return [(first + start, first + stop)
            for first, last in segments for start, stop in _finite_runs(excluded[first:last])]


def _prepare_fft(rows, target, limit):
    missing = np.isnan(rows).any() or np.isnan(target).any()
    squared = rows * rows
    norm = np.sqrt(np.nansum(squared, axis=1) if missing else squared.sum(axis=1))
    if np.any(norm == 0):
        raise ValueError("Legacy iCOshift cannot correlate a zero-norm sample interval")
    signals = rows / norm[:, None]
    target_norm = np.sqrt(np.nansum(target * target) if missing else np.sum(target * target))
    reference = target / (target_norm or 1.0)
    if not missing:
        return signals, reference, 0

    offsets = np.empty(len(rows), dtype=np.intp)
    for i, row in enumerate(signals):
        runs = _finite_runs(np.isnan(row))
        if len(runs) != 1:
            raise ValueError("Individual spectra can only have leading or trailing NaNs within an interval")
        first, stop = runs[0]
        # The archive compares a one-based start and the block row count.
        if max(first + 1, len(rows) - stop) > limit:
            raise ValueError("Missing-values band larger than admitted shift")
        offsets[i] = first
        row[:stop - first] = row[first:stop]
        if stop < row.size:
            row[stop - first:] = 0
    runs = _finite_runs(np.isnan(reference))
    if len(runs) != 1:
        raise ValueError("Reference has an unsupported missing-value pattern")
    first, stop = runs[0]
    reference[:stop - first] = reference[first:stop]
    # The archived inclusive assignment also zeroes the last valid point.
    reference[stop - first - 1:] = 0
    return signals, reference, offsets - first


def _find_shifts(rows, target, limit):
    shifts = np.empty(rows.shape[0], dtype=np.intp)
    length = rows.shape[1] + limit
    lags = np.arange(-limit, limit + 1, dtype=np.intp)
    indices = lags % length
    # Retain the archive's FFT length and row blocking. iCOshift never uses
    # the warped matrix that its FFT helper computes as a side result.
    blocks = min(len(rows), (rows.nbytes + (1 << 25) - 1) // (1 << 25))
    small, extra = divmod(len(rows), blocks)
    first = 0
    for block in range(blocks):
        stop = first + small + (block < extra)
        samples, reference, offsets = _prepare_fft(rows[first:stop], target, limit)
        ft = rfft(samples, n=length, axis=-1)
        ft *= rfft(reference, n=length).conj()
        cc = irfft(ft, n=length, axis=-1)
        shifts[first:stop] = lags[np.argmax(cc[:, indices], axis=1)] + offsets
        first = stop
    return shifts


def _align_segment(rows, target, max_shift, fill, window=slice(None)):
    width = rows[:, window].shape[1]
    step = int(width * 0.05)
    if max_shift == "b":
        limit = max(step, 10)
        final_trial = False
    else:
        limit = width - 1 if max_shift == "f" else max_shift
        final_trial = True
    while True:
        shifts = _find_shifts(rows[:, window], target[window], limit)
        if final_trial or limit + step >= width or step == 0:
            break
        final_trial = np.max(np.abs(shifts)) != limit
        limit += step
    if np.max(np.abs(shifts)) > limit:
        raise ValueError("Missing-value offsets exceed the archive's search window")

    width = rows.shape[1]
    result = np.empty_like(rows)
    for i, lag in enumerate(np.clip(shifts, -width, width)):
        row = rows[i]
        if lag > 0:
            result[i, :width - lag] = row[lag:]
            result[i, width - lag:] = row[-1] if fill == "edge" else np.nan
        elif lag < 0:
            result[i, -lag:] = row[:width + lag]
            result[i, :-lag] = row[0] if fill == "edge" else np.nan
        else:
            result[i] = row
    return result, shifts


def _mean_without_nan(data):
    if not np.isnan(data).any():
        return data.mean(axis=0)
    count = np.count_nonzero(~np.isnan(data), axis=0)
    return np.divide(np.nansum(data, axis=0), count, out=np.full(data.shape[1], np.nan), where=count != 0)


def _max_target(rows):
    scores = np.sum(rows, axis=1)
    return rows[np.argmax(np.where(np.isnan(scores), -np.inf, scores))]


def align(data, *, target="average2", intervals="whole", max_shift="f", fill="edge",
          co_shift=False, co_shift_max=None, scale=None, scale_units=False, average2_multiplier=3.0):
    """Align rows by whole spectrum, interval count, string width or endpoint pairs.

    A consecutive one-based sequence selects a reference signal for shifting
    the entire row. A string such as '8.1-7.3' selects it in scale units.
    The numerical result has no TopSpin I/O or legacy plotting side effects.
    """
    rows = np.asarray(data, dtype=np.float64, order="C")
    if rows.ndim != 2 or not rows.shape[0] or rows.shape[1] < 2 or np.isinf(rows).any():
        raise ValueError("Expected a nonempty matrix of spectra with at least two points and no infinities")
    points = rows.shape[1]
    scale = np.arange(1, points + 1, dtype=float) if scale is None else np.asarray(scale, dtype=float)
    if scale.shape != (points,) or not np.isfinite(scale).all():
        raise ValueError("Expected one finite scale value per point")
    delta = np.diff(scale)
    if not (np.all(delta > 0) or np.all(delta < 0)):
        raise ValueError("Scale must be strictly monotonic")
    if isinstance(max_shift, str):
        max_shift = max_shift.lower()
        if max_shift not in {"f", "b"}:
            raise ValueError("Search must be a positive integer, 'f' or 'b'")
    else:
        if not np.isfinite(max_shift) or max_shift <= 0:
            raise ValueError("Maximum shift must be positive and finite")
        if scale_units:
            max_shift = _scale_delta(max_shift, scale)
        if max_shift < 1 or int(max_shift) != max_shift:
            raise ValueError("Maximum shift must represent a positive integer number of points")
        max_shift = int(max_shift)
    if fill not in {"edge", "nan"} or not np.isfinite(average2_multiplier):
        raise ValueError("Expected edge or NaN fill and a finite average2 multiplier")

    name = target.lower() if isinstance(target, str) else None
    if name in {"average", "average2"}:
        reference = _mean_without_nan(rows)
    elif name == "median":
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="All-NaN slice encountered", category=RuntimeWarning)
            reference = np.nanmedian(rows, axis=0)
    elif name == "max":
        reference = np.zeros(points)
    elif name is None:
        reference = np.array(target, dtype=float, copy=True)
        if reference.shape != (points,) or np.isinf(reference).any():
            raise ValueError("An explicit target must be one spectrum of the same width")
    else:
        raise ValueError(f"Unknown target: {target}")

    spans, ref_mode = _spans(intervals, scale, scale_units)
    whole = isinstance(intervals, str) and intervals.lower() == "whole"
    preliminary_shift = 0
    if co_shift and not whole:
        first_limit = max_shift if co_shift_max is None else co_shift_max
        if co_shift_max is not None and scale_units:
            first_limit = _scale_delta(co_shift_max, scale)
        if name == "max":
            reference = _mean_without_nan(rows)
        preliminary = align(rows, target=reference, max_shift=first_limit)
        rows = preliminary.spectra
        preliminary_shift = preliminary.shifts
        if name in {"average", "average2"}:
            reference = _mean_without_nan(rows)
    if isinstance(max_shift, int) and not ref_mode and any(stop - start <= max_shift for start, stop in spans):
        raise ValueError("Maximum shift must be smaller than each interval")

    fragments = None
    if np.isnan(rows).any() or np.isnan(reference).any():
        usable = _missing_spans(rows, reference, spans)
        if not usable or (ref_mode and len(usable) != 1):
            raise ValueError("The missing-value pattern leaves no usable reference interval")
        if ref_mode:
            spans = usable
        elif len(usable) != len(spans):
            if whole:
                if any(stop - start < 2 for start, stop in usable):
                    raise ValueError("Whole-spectrum fragments must have at least two points")
                # RemoveNaN receives the target before the sample rows. The
                # archive consults that stack with sample-relative indices.
                boundary_nan = np.isnan(np.vstack((reference, rows)))[:-1]
                fragments = usable, boundary_nan
                selected = np.concatenate([np.arange(start, stop) for start, stop in usable])
                spans = [(0, selected.size)]
                rows = np.pad(rows[:, selected], ((0, 0), (0, len(usable))), constant_values=np.nan)
                reference = np.pad(reference[selected], (0, len(usable)), constant_values=np.nan)
            else:
                spans = usable

    out = rows.copy()
    if ref_mode:
        first, stop = spans[0]
        region = slice(first, stop)
        if name == "max":
            reference[region] = _max_target(rows[:, region])
        valid = ~np.isnan(rows).all(axis=1)
        shifts = np.full((len(rows), 1), np.nan)
        if valid.any():
            out[valid], shifts[valid, 0] = _align_segment(rows[valid], reference, max_shift, fill, region)
        return Alignment(out, np.array([[1, first + 1, stop]]), shifts + preliminary_shift, reference)

    shifts = np.zeros((len(rows), len(spans)), dtype=np.intp)
    for pass_number in range(2 if name == "average2" else 1):
        for column, (first, stop) in enumerate(spans):
            section = slice(first, stop)
            raw = rows[:, section]
            if pass_number:
                average = out[:, section].mean(axis=0)
                minimum = np.nanmin(average) if not np.isnan(average).all() else np.nan
                goal = (average - minimum) * average2_multiplier
            elif name == "max":
                goal = _max_target(raw)
                reference[section] = goal
            else:
                goal = reference[section]
            valid = ~np.isnan(raw).all(axis=1)
            if np.isnan(goal).all() or not valid.any():
                out[:, section] = raw
                continue
            if valid.all():
                out[:, section], shifts[:, column] = _align_segment(raw, goal, max_shift, fill)
            else:
                out[valid, section], shifts[valid, column] = _align_segment(raw[valid], goal, max_shift, fill)
            if pass_number:
                reference[section] = goal

    if fragments is not None:
        spans_to_restore, boundary_nan = fragments
        restored = np.full((len(rows), points), np.nan)
        cursor = 0
        for first, stop in spans_to_restore:
            restored[:, first:stop] = out[:, cursor:cursor + stop - first]
            cursor += stop - first
            for row, lag in enumerate(shifts[:, 0]):
                if lag < 0 and first > 0 and boundary_nan[row, first - 1]:
                    restored[row, first:first - lag + 1] = np.nan
                elif lag > 0 and stop < points and boundary_nan[row, stop]:
                    restored[row, stop - lag:stop] = np.nan
        out = restored
    table = np.array([(i, first + 1, stop, stop - first)
                      for i, (first, stop) in enumerate(spans, start=1)])
    return Alignment(out, table, shifts + preliminary_shift, reference)
