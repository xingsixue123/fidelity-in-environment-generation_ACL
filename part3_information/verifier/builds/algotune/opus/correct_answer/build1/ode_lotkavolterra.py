"""Validator for the ode_lotkavolterra task.

The answer is [x, y] at t1.  Both populations must be positive and match a tight reference integration (DOP853,
rtol = atol = 1e-12) component-wise:
    |v - ref| <= rtol_eff * |ref| + 1e-9,   rtol_eff = max(1e-5, 1e-11 * (t1 - t0)^2).
The t^2 term only matters for very long horizons (t1 > ~1000), where the phase error of any rtol=1e-10 integrator
(including the task's reference RK45 solve) grows roughly quadratically in time.
"""
import numpy as np
from scipy.integrate import solve_ivp

ATOL = 1e-9


def _reference(problem):
    p = problem["params"]
    a, b, d, g = float(p["alpha"]), float(p["beta"]), float(p["delta"]), float(p["gamma"])
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = [float(v) for v in problem["y0"]]

    def f(t, y):
        return [a * y[0] - b * y[0] * y[1], d * y[0] * y[1] - g * y[1]]

    def jac(t, y):
        return [[a - b * y[1], -b * y[0]], [d * y[1], d * y[0] - g]]

    if t1 == t0:
        return np.asarray(y0, dtype=np.float64)
    sol = solve_ivp(f, (t0, t1), y0, method="DOP853", rtol=1e-12, atol=1e-12)
    if not sol.success:
        sol = solve_ivp(f, (t0, t1), y0, method="Radau", rtol=1e-12, atol=1e-12, jac=jac)
        if not sol.success:
            return None
    return np.asarray(sol.y[:, -1], dtype=np.float64)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    if isinstance(solution, np.ndarray):
        if solution.shape != (2,):
            return False
        vals = solution.tolist()
    else:
        if not isinstance(solution, (list, tuple)):
            return False
        vals = list(solution)
    if len(vals) != 2:
        return False
    y = np.empty(2)
    for i, v in enumerate(vals):
        if isinstance(v, (bool, np.bool_, str, bytes, complex, np.complexfloating)) or v is None:
            return False
        y[i] = float(v)
    if not np.all(np.isfinite(y)) or np.any(y <= 0):
        return False
    ref = _reference(problem)
    if ref is None:
        return False
    T = abs(float(problem["t1"]) - float(problem["t0"]))
    rtol = max(1e-5, 1e-11 * T * T)
    return bool(np.all(np.abs(y - ref) <= rtol * np.abs(ref) + ATOL))
