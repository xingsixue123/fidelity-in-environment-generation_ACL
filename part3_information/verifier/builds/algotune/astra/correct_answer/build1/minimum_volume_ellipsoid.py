"""Standalone solution validator for minimum_volume_ellipsoid."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], float)
        n, d = points.shape
        X = _real(solution["ellipsoid"]["X"], (d, d))
        Y = _real(solution["ellipsoid"]["Y"], (d,))
        reported = float(_real(solution["objective_value"], ()))
        if not _close(X, X.T, rtol=0, atol=1e-7):
            return False
        eigenvalues = np.linalg.eigvalsh((X+X.T)/2)
        if np.any(eigenvalues <= 0):
            return False
        norms = np.linalg.norm(points @ X.T + Y, axis=1)
        if not np.all(np.isfinite(norms)) or np.any(norms > 1 + 2e-6):
            return False
        actual = float(-np.log(eigenvalues).sum())
        tol = 1e-5 * max(1.0, abs(actual), d)
        if abs(reported-actual) > tol:
            return False
        V, z = cp.Variable((d, d), symmetric=True), cp.Variable(d)
        opt = cp.Problem(cp.Minimize(-cp.log_det(V)),
                         [cp.norm(points @ V + z[None, :], axis=1) <= 1])
        opt.solve(solver=cp.CLARABEL, verbose=False)
        return bool(opt.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) and
                    np.isfinite(opt.value) and abs(actual-opt.value) <= tol)
    except Exception:
        return False
