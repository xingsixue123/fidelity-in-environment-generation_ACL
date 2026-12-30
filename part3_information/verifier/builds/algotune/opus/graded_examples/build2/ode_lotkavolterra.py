"""Validator for ode_lotkavolterra.

Solution: [x, y] at t1 (list/tuple/1-D array of 2 finite numbers, both > 0 as required by the description).
Accepted iff numpy.allclose(solution, target, rtol=1e-5, atol=1e-8) where target is the reference solution
(solve_ivp RK45, rtol = atol = 1e-10, exactly as the task module), or - if that fails - a more accurate
DOP853 (rtol = atol = 1e-12) solution, so answers more accurate than the reference are never penalised.
"""
import numpy as np
from scipy.integrate import solve_ivp

_RTOL = 1e-5
_ATOL = 1e-8


def _rhs(params):
    a = params["alpha"]
    b = params["beta"]
    d = params["delta"]
    g = params["gamma"]

    def f(t, y):
        x, z = y
        return np.array([a * x - b * x * z, d * x * z - g * z])
    return f


def _integrate(problem, method, tol):
    sol = solve_ivp(_rhs(problem["params"]), [problem["t0"], problem["t1"]], np.array(problem["y0"], dtype=float),
                    method=method, rtol=tol, atol=tol)
    if not sol.success:
        return None
    return sol.y[:, -1]


def _check(problem, solution):
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    s = np.asarray(solution)
    if s.dtype == object or s.dtype.kind not in "iuf" or s.shape != (2,):
        return False
    s = s.astype(float)
    if not np.all(np.isfinite(s)) or np.any(s <= 0):
        return False
    ref = _integrate(problem, "RK45", 1e-10)
    if ref is not None and np.allclose(s, ref, rtol=_RTOL, atol=_ATOL):
        return True
    hi = _integrate(problem, "DOP853", 1e-12)
    if hi is not None and np.allclose(s, hi, rtol=_RTOL, atol=_ATOL):
        return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
