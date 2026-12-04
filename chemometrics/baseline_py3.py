"""Numerical ports of the archived Octave airPLS and MSBC kernels.

airPLS follows the 2011 implementation credited to Zhi-Min Zhang.
The MSBC algorithm and update order follow the server archive. Research
copy pending distribution review. Inputs and outputs are float64 arrays
with samples on rows. TopSpin's optional negative clipping is separate.
"""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import repeat
from math import ceil, comb, floor
from numbers import Integral

import numpy as np
from scipy.linalg import cho_solve_banded, cholesky_banded, solveh_banded

from airpls_solver import SecondDifferenceSolver

LEGACY_NEGATIVE_CAP = -0.0002 * 83270880.17


@dataclass(frozen=True)
class BaselineResult:
    corrected: np.ndarray
    baseline: np.ndarray


@dataclass(frozen=True)
class MSBCResult(BaselineResult):
    relaxation: np.ndarray
    weights: np.ndarray


def _spectra(values):
    values = np.asarray(values, dtype=np.float64, order="C")
    if values.ndim != 2 or not values.size or not np.isfinite(values).all():
        raise ValueError("Expected a nonempty two-dimensional matrix of finite spectra")
    return values


def _nonnegative(value, name):
    if not np.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be nonnegative and finite")


def _probability(value, name):
    if not np.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be between zero and one")


def _gram_bands(points, order):
    """Return D.T @ D in LAPACK lower-band storage for D = diff(I, order)."""
    bands = np.zeros((order + 1, points), dtype=np.float64, order="F")
    stencil = [(-1) ** (order - i) * comb(order, i) for i in range(order + 1)]
    width = points - order
    for lag, band in enumerate(bands):
        for offset in range(order + 1 - lag):
            band[offset:offset + width] += stencil[offset] * stencil[offset + lag]
    return bands


def airpls(spectra, *, lam=1e8, order=2, wep=0.1, p=0.05, itermax=20, workers=1):
    """Fit the archived per-spectrum airPLS baseline.

    The standalone Octave lambda default is 1e8. Pass lam=1e10 for the
    primary legacy TopSpin wrapper preset. Larger order-two batches can
    use separate Python processes to fit independent spectra in parallel.
    """
    data = _spectra(spectra)
    points = data.shape[1]
    _nonnegative(lam, "lambda")
    _probability(p, "endpoint weight")
    _probability(wep, "endpoint weight fraction")
    if not isinstance(order, Integral) or not 0 <= order < points:
        raise ValueError("Difference order must be an integer below the spectrum width")
    if not isinstance(itermax, Integral) or itermax < 1:
        raise ValueError("Iteration limit must be a positive integer")
    if not isinstance(workers, Integral) or not 1 <= workers <= 61:
        raise ValueError("Worker count must be an integer from 1 to 61")
    # The right range starts at floor(n - n*wep) in one-based Octave.
    first_right = floor(points - points * wep) - 1
    if first_right < 0:
        raise ValueError("The endpoint fraction makes the legacy right index fall below one")
    left_stop = ceil(points * wep)
    parameters = (lam, order, p, itermax, first_right, left_stop)
    workers = min(workers, len(data))
    if order == 2 and workers > 1 and data.size >= 250_000:
        # airPLS weights depend only on the current row, so groups can run independently.
        # Two groups per worker keep the pool occupied when convergence times differ.
        groups = np.array_split(data, min(2 * workers, len(data)))
        with ProcessPoolExecutor(max_workers=workers) as pool:
            baseline = np.concatenate(list(pool.map(_airpls_baseline, groups, repeat(parameters))))
    else:
        baseline = _airpls_baseline(data, parameters)
    return BaselineResult(data - baseline, baseline)


def _airpls_baseline(data, parameters):
    lam, order, p, itermax, first_right, left_stop = parameters
    points = data.shape[1]
    system = _gram_bands(points, order)
    system *= lam
    solver = None
    if order == 2:
        system = np.ascontiguousarray(system)
        solver = SecondDifferenceSolver(points)
    penalty_diagonal = system[0].copy()
    baseline = np.empty_like(data)
    for i, row in enumerate(data):
        weights = np.ones(points)
        threshold = 0.001 * np.abs(row).sum()
        for iteration in range(1, itermax + 1):
            system[0] = penalty_diagonal + weights
            rhs = weights * row
            if solver is None:
                factor = cholesky_banded(system, lower=True, check_finite=False)
                fit = cho_solve_banded((factor, True), rhs, check_finite=False)
            else:
                fit = solver(system, rhs)
            residual = row - fit
            negative = residual < 0
            negative_sum = -residual[negative].sum()
            if negative_sum < threshold:
                break
            # Endpoint weights replace the nonnegative values first. The
            # exponential update then overwrites negative endpoints.
            weights.fill(0)
            weights[:left_stop] = p
            weights[first_right:] = p
            weights[negative] = iteration * np.exp(-residual[negative] / negative_sum)
        baseline[i] = fit
    return baseline


def _relaxation(residual, mean):
    squared_norm = mean @ mean
    if squared_norm == 0:
        raise ValueError("The archived MSBC relaxation is undefined for a zero-norm mean")
    return (residual @ mean) / squared_norm


def msbc(spectra, *, lam, mu0, p=0.0):
    """Run ten archived coupled baseline sweeps, in the supplied row order.

    Relaxation history has shape (samples, 11). The weight history has
    shape (samples * points, 10) with each sweep flattened column-first,
    matching Octave's reshape.
    """
    data = _spectra(spectra)
    rows, points = data.shape
    if rows < 2 or points < 3:
        raise ValueError("MSBC needs at least two spectra and three points")
    _nonnegative(lam, "lambda")
    _probability(p, "asymmetry")
    mu = np.asarray(mu0, dtype=float)
    if mu.ndim == 0:
        mu = np.full(rows, mu)
    if mu.shape != (rows,) or not np.isfinite(mu).all() or np.any(mu < 0):
        raise ValueError("mu0 must be nonnegative and either scalar or one value per spectrum")

    penalty = _gram_bands(points, 2)
    system = np.empty_like(penalty, order="F")
    weights = np.ones_like(data)
    baseline = np.repeat(data.min(axis=0)[None, :], rows, axis=0)
    residual = data - baseline
    total = residual.sum(axis=0)
    relaxation = np.ones(rows)
    relaxation_history = np.empty((rows, 11))
    relaxation_history[:, 0] = _relaxation(data, data.mean(axis=0))
    weight_history = np.empty((rows * points, 10), order="F")
    scaled_data = lam * data

    for sweep in range(10):
        for i in range(rows):
            g = relaxation[i] * (2 - relaxation[i])
            np.multiply(penalty, mu[i], out=system)
            system[0] += lam * weights[i] + (rows - g)
            right = rows * data[i] - g * baseline[i] - g * total + scaled_data[i] * weights[i]
            fit = solveh_banded(system, right, lower=True, check_finite=False)
            # Later rows immediately see this update, as in the archived
            # inner loop. A running sum avoids rebuilding an m by n array.
            total += baseline[i] - fit
            baseline[i] = fit
            weights[i] = np.where(data[i] <= fit, 1 - p, p)
        residual = data - baseline
        total = residual.sum(axis=0)
        relaxation = _relaxation(residual, total / rows)
        relaxation_history[:, sweep + 1] = relaxation
        weight_history[:, sweep] = weights.ravel(order="F")
    return MSBCResult(residual, baseline, relaxation_history, weight_history)
