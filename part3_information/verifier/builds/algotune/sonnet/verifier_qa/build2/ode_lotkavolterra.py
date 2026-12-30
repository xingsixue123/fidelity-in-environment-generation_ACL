"""Validator for the ode_lotkavolterra task (numpy + scipy).

The answer (final state [x, y]) must have y0's shape, be finite and non-negative, and satisfy
|y - ref| <= 1e-8 + 1e-5 |ref| elementwise against solve_ivp RK45 (rtol = atol = 1e-10) recomputed here.
A failed reference rejects.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _reference(problem):
    from scipy.integrate import solve_ivp
    y0 = np.array(problem['y0'], dtype=np.float64)
    t0, t1 = float(problem['t0']), float(problem['t1'])
    p = problem['params']
    alpha, beta, delta, gamma = float(p['alpha']), float(p['beta']), float(p['delta']), float(p['gamma'])

    def f(t, y):
        x, yy = y
        return np.array([alpha * x - beta * x * yy, delta * x * yy - gamma * yy])

    sol = solve_ivp(f, [t0, t1], y0, method='RK45', rtol=1e-10, atol=1e-10)
    if not sol.success:
        return None
    return np.asarray(sol.y[:, -1], dtype=np.float64)


def _check(problem, solution):
    y0 = np.array(problem['y0'], dtype=np.float64)
    if not _seq(solution):
        return False
    a = np.asarray(solution)
    if a.dtype.kind not in 'fiu':
        return False
    a = a.astype(np.float64)
    if a.shape != y0.shape or not np.all(np.isfinite(a)) or np.any(a < 0):
        return False
    try:
        ref = _reference(problem)
    except Exception:
        ref = None
    if ref is None or ref.shape != a.shape or not np.all(np.isfinite(ref)):
        return False
    return bool(np.all(np.abs(a - ref) <= 1e-8 + 1e-5 * np.abs(ref)))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
