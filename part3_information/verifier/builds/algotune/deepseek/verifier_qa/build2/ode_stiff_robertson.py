"""Validator for the stiff Robertson chemical-kinetics ODE task."""
from functools import lru_cache
import numpy as np
from scipy.integrate import solve_ivp


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def _make_rhs(k):
    k1, k2, k3 = k

    def rhs(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])

    return rhs


@lru_cache(maxsize=16)
def _cached_refs(t0, t1, y0_key, k_key):
    y0 = np.asarray(y0_key, dtype=float)
    rhs = _make_rhs(k_key)
    try:
        radau = solve_ivp(rhs, [t0, t1], y0, method='Radau',
                          rtol=1e-11, atol=1e-9, dense_output=False)
        bdf = solve_ivp(rhs, [t0, t1], y0, method='BDF',
                        rtol=5e-10, atol=1e-9, dense_output=False)
    except Exception:
        return None
    if (not radau.success or radau.y.shape[1] == 0
            or not bdf.success or bdf.y.shape[1] == 0):
        return None
    yr = np.asarray(radau.y[:, -1], dtype=float)
    yb = np.asarray(bdf.y[:, -1], dtype=float)
    if not (np.all(np.isfinite(yr)) and np.all(np.isfinite(yb))):
        return None
    return yr, yb


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem['y0'], dtype=float)
        k = np.asarray(problem['k'], dtype=float)
        t0 = float(problem['t0'])
        t1 = float(problem['t1'])
        if y0.ndim != 1 or k.ndim != 1 or y0.shape[0] != 3 or k.shape[0] != 3:
            return False
        if not (np.all(np.isfinite(y0)) and np.all(np.isfinite(k))):
            return False
        if not _is_seq(solution):
            return False
        y = _numeric_array(solution)
        if y is None or y.ndim != 1 or y.shape != y0.shape or not np.all(np.isfinite(y)):
            return False
        if np.any(y < -1e-10):
            return False
        if abs(float(np.sum(y)) - float(np.sum(y0))) > 5e-6:
            return False

        refs = _cached_refs(t0, t1, tuple(float(v) for v in y0),
                            tuple(float(v) for v in k))
        if refs is None:
            return False
        yr, yb = refs
        agree = np.all(np.abs(yr - yb) <= 5e-9 + 5e-6 * np.abs(yb))
        if agree:
            rtol, atol = 3e-6, 3e-9
        else:
            rtol, atol = 1e-5, 1e-8
        if not np.all(np.abs(y - yr) <= atol + rtol * np.abs(yr)):
            return False
        if not np.all(np.abs(y - yb) <= atol + rtol * np.abs(yb)):
            return False
        return True
    except Exception:
        return False
