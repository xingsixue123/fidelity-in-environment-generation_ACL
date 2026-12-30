"""Validator for ode_lotkavolterra.

Accept iff the answer is a sequence/array of exactly 2 finite, strictly positive numbers [x, y] that
matches the benchmark reference solution at t1 (solve_ivp RK45, rtol=atol=1e-10, recomputed here)
element-wise with |sol - ref| <= 1e-8 + 1e-5 * |ref|.
"""
import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def _reference(problem):
    from scipy.integrate import solve_ivp

    y0 = np.array(problem["y0"], dtype=float)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    params = problem["params"]
    alpha = float(params["alpha"])
    beta = float(params["beta"])
    delta = float(params["delta"])
    gamma = float(params["gamma"])

    def f(t, y):
        x, z = y
        return np.array([alpha * x - beta * x * z, delta * x * z - gamma * z])

    sol = solve_ivp(f, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
    if not sol.success:
        return None
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        try:
            y = np.asarray(solution)
        except Exception:
            return False
        if y.dtype.kind not in "iuf" or y.shape != (2,):
            return False
        y = y.astype(float)
        if not np.all(np.isfinite(y)) or np.any(y <= 0):
            return False
        ref = _reference(problem)
        if ref is None:
            return False
        return bool(np.all(np.abs(y - ref) <= _ATOL + _RTOL * np.abs(ref)))
    except Exception:
        return False
