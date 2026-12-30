"""Validator for the ode_lotkavolterra task.

The answer [x(t1), y(t1)] (list/tuple/array of 2 finite, strictly positive numbers) is
compared with a high-accuracy solution (DOP853, rtol = atol = 1e-13).  Required
relative accuracy per component:
    |y_sol - y_true| <= tol * |y_true| + 1e-12,
    tol = max(1e-5, 10 * e_ref),
where e_ref is the relative error of the task's own reference integrator (RK45,
rtol = atol = 1e-10), which grows with t1 because of phase drift of the oscillation
(~1e-6 at t1 = 1000, ~4e-6 at t1 = 2000).  So answers as accurate as (10x) the reference
are always accepted, and the requirement is never stricter than 1e-5 relative.
"""
import numpy as np
from scipy.integrate import solve_ivp


def _vec(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64).ravel()
    if a.shape != (n,) or np.asarray(x).ndim != 1 or not np.all(np.isfinite(a)):
        return None
    return a


def _rhs(params):
    a, b, dl, g = (float(params["alpha"]), float(params["beta"]),
                   float(params["delta"]), float(params["gamma"]))

    def f(t, y):
        return np.array([a * y[0] - b * y[0] * y[1], dl * y[0] * y[1] - g * y[1]])

    return f


def _check(problem, solution):
    y0 = np.asarray(problem["y0"], dtype=np.float64)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    f = _rhs(problem["params"])
    sol = _vec(solution, 2)
    if sol is None:
        return False
    if np.any(sol <= 0):
        return False
    if t1 == t0:
        truth = y0
        e_ref = 0.0
    else:
        r = solve_ivp(f, (t0, t1), y0, method="DOP853", rtol=1e-13, atol=1e-13)
        if not r.success:
            return False
        truth = r.y[:, -1]
        ref = solve_ivp(f, (t0, t1), y0, method="RK45", rtol=1e-10, atol=1e-10)
        if ref.success:
            e_ref = float(np.max(np.abs(ref.y[:, -1] - truth) / np.abs(truth)))
        else:
            e_ref = 0.0
    tol = max(1e-5, 10.0 * e_ref)
    return bool(np.all(np.abs(sol - truth) <= tol * np.abs(truth) + 1e-12))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
