"""Validator for the Lotka-Volterra ODE task."""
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


def _reference(problem):
    y0 = np.asarray(problem['y0'], dtype=float)
    t0 = float(problem['t0'])
    t1 = float(problem['t1'])
    params = problem['params']

    def rhs(t, y):
        x, yy = y
        a = float(params['alpha'])
        b = float(params['beta'])
        d = float(params['delta'])
        g = float(params['gamma'])
        return np.array([a * x - b * x * yy, d * x * yy - g * yy])

    try:
        sol = solve_ivp(rhs, [t0, t1], y0, method='RK45', rtol=1e-10,
                        atol=1e-10, dense_output=False)
    except Exception:
        return None
    if not sol.success or sol.y.shape[1] == 0:
        return None
    out = np.asarray(sol.y[:, -1], dtype=float)
    if not np.all(np.isfinite(out)):
        return None
    return out


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem['y0'], dtype=float)
        if y0.ndim != 1 or y0.shape[0] == 0:
            return False
        if not _is_seq(solution):
            return False
        y = _numeric_array(solution)
        if y is None or y.ndim != 1 or y.shape != y0.shape:
            return False
        if not np.all(np.isfinite(y)):
            return False
        if np.any(y < -1e-9):
            return False
        ref = _reference(problem)
        if ref is None:
            return False
        if not np.all(np.abs(y - ref) <= 1e-8 + 1e-5 * np.abs(ref)):
            return False
        return True
    except Exception:
        return False
