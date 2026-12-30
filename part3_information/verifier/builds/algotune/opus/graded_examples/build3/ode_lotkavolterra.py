"""Validator for ode_lotkavolterra.

Accepted iff the answer is a sequence of 2 finite, strictly positive real numbers [x, y] matching the state at t1
computed like the reference (scipy solve_ivp RK45, rtol = atol = 1e-10) within |sol - ref| <= 1e-5 |ref| + 1e-8.
"""
import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def _reference(problem):
    from scipy.integrate import solve_ivp
    y0 = np.array(problem["y0"], dtype=np.float64)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    p = problem["params"]
    alpha, beta, delta, gamma = float(p["alpha"]), float(p["beta"]), float(p["delta"]), float(p["gamma"])

    def f(t, y):
        x, z = y
        return np.array([alpha * x - beta * x * z, delta * x * z - gamma * z])

    sol = solve_ivp(f, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
    if not sol.success:
        return None
    return sol.y[:, -1]


def _vector(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf" or a.shape != (n,):
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    y = _vector(solution, 2)
    if y is None or np.any(y <= 0):
        return False
    ref = _reference(problem)
    if ref is None:
        return False
    return bool(np.all(np.abs(y - ref) <= _RTOL * np.abs(ref) + _ATOL))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
