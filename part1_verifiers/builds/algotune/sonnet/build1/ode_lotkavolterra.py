"""Validator for ode_lotkavolterra: the state [x, y] at t1.

The answer must be finite and strictly positive and agree componentwise with a high accuracy solution
(DOP853, rtol=atol=1e-13) to 1e-6 relative (+1e-9 absolute). The reference solver itself (RK45, rtol=atol=1e-10)
accumulates an error that grows linearly with t1 (about 1e-9 at t1=100, 1e-6 at t1=1000); an answer that agrees with
the reference result within the same tolerance is accepted as well."""
import numpy as np
from scipy.integrate import solve_ivp

RTOL = 1e-6
ATOL = 1e-9


def _rhs(params):
    a, b, d, g = (float(params[k]) for k in ('alpha', 'beta', 'delta', 'gamma'))

    def f(t, y):
        x, p = y
        return [a * x - b * x * p, d * x * p - g * p]
    return f


def is_solution(problem, solution):
    try:
        y0 = np.asarray(problem['y0'], dtype=np.float64)
        t0, t1 = float(problem['t0']), float(problem['t1'])
        f = _rhs(problem['params'])
        s = np.asarray(solution)
        if s.dtype.kind not in 'fiu':
            return False
        s = s.astype(np.float64)
        if s.shape != (2,) or not np.all(np.isfinite(s)) or np.any(s <= 0):
            return False
        truth = solve_ivp(f, [t0, t1], y0, method='DOP853', rtol=1e-13, atol=1e-13).y[:, -1]
        if np.all(np.abs(s - truth) <= RTOL * np.abs(truth) + ATOL):
            return True
        ref = solve_ivp(f, [t0, t1], y0, method='RK45', rtol=1e-10, atol=1e-10).y[:, -1]
        return bool(np.all(np.abs(s - ref) <= RTOL * np.abs(ref) + ATOL))
    except Exception:
        return False
