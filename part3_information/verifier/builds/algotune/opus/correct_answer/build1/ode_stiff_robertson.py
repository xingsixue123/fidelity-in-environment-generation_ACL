"""Validator for the ode_stiff_robertson task.

The answer is [y1, y2, y3] at t1.  It is compared component-wise with a tight reference integration (LSODA via
odeint with the analytic Jacobian, rtol 1e-11 / atol 1e-15; Radau fallback), whose own error is ~1e-9 relative:
|y_i - ref_i| <= 1e-5 * |ref_i| + 1e-11.  The small atol keeps the tiny y2 component meaningful.
"""
import math
import warnings

import numpy as np
from scipy.integrate import odeint, solve_ivp

RTOL = 1e-5
ATOL = 1e-11


def _reference(t0, t1, y0, k):
    k1, k2, k3 = k

    def f(y, t):
        return [-k1 * y[0] + k3 * y[1] * y[2], k1 * y[0] - k2 * y[1] ** 2 - k3 * y[1] * y[2], k2 * y[1] ** 2]

    def jac(y, t):
        return [[-k1, k3 * y[2], k3 * y[1]],
                [k1, -2.0 * k2 * y[1] - k3 * y[2], -k3 * y[1]],
                [0.0, 2.0 * k2 * y[1], 0.0]]

    if t1 == t0:
        return np.asarray(y0, dtype=np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            sol, info = odeint(f, y0, [t0, t1], Dfun=jac, rtol=1e-11, atol=1e-15, mxstep=10 ** 7, full_output=True)
            if info.get("message", "") == "Integration successful." and np.all(np.isfinite(sol[-1])):
                return np.asarray(sol[-1], dtype=np.float64)
        except Exception:
            pass
        res = solve_ivp(lambda t, y: f(y, t), (t0, t1), y0, method="Radau", rtol=1e-11, atol=1e-15,
                        jac=lambda t, y: jac(y, t))
        if not res.success:
            return None
        return np.asarray(res.y[:, -1], dtype=np.float64)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = [float(v) for v in problem["y0"]]
    k = [float(v) for v in problem["k"]]
    if len(y0) != 3 or len(k) != 3:
        return False
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    if isinstance(solution, np.ndarray):
        if solution.shape != (3,):
            return False
        vals = solution.tolist()
    else:
        if not isinstance(solution, (list, tuple)):
            return False
        vals = list(solution)
    if len(vals) != 3:
        return False
    y = np.empty(3)
    for i, v in enumerate(vals):
        if isinstance(v, (bool, np.bool_, str, bytes, complex, np.complexfloating)) or v is None:
            return False
        y[i] = float(v)
    if not np.all(np.isfinite(y)):
        return False
    ref = _reference(t0, t1, y0, k)
    if ref is None:
        return False
    return bool(np.all(np.abs(y - ref) <= RTOL * np.abs(ref) + ATOL))
