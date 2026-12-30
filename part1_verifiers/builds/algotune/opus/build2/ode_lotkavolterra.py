"""Validator for the ode_lotkavolterra task.

Solution: [x(t1), y(t1)] (two finite, strictly positive numbers).  It is compared with a high-accuracy
solution (DOP853, rtol = atol = 1e-12) using |s - r| <= ATOL + RTOL*|r| componentwise.  Because the
reference solver (RK45, 1e-10) itself drifts by ~1e-9 * t1 relative over long horizons, an answer within
the same tolerance of the reference's own output is accepted too.
"""
import numbers

import numpy as np
from scipy.integrate import solve_ivp

RTOL = 1e-5
ATOL = 1e-8


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _rhs_factory(params):
    a, b, d, g = (float(params["alpha"]), float(params["beta"]), float(params["delta"]), float(params["gamma"]))

    def f(t, y):
        x, z = y
        return np.array([a * x - b * x * z, d * x * z - g * z])

    def jac(t, y):
        x, z = y
        return np.array([[a - b * z, -b * x], [d * z, d * x - g]])
    return f, jac


def _close(s, r):
    return bool(np.all(np.abs(s - r) <= ATOL + RTOL * np.abs(r)))


def _check(problem, solution):
    y0 = np.asarray(problem["y0"], dtype=np.float64)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    s = _real_array(solution)
    if s is None or s.shape != (2,) or not np.all(np.isfinite(s)):
        return False
    if np.any(s <= 0):
        return False                       # populations must stay positive
    f, _ = _rhs_factory(problem["params"])
    if t1 == t0:
        return _close(s, y0)
    sol = solve_ivp(f, [t0, t1], y0, method="DOP853", rtol=1e-12, atol=1e-12)
    if sol.success and np.all(np.isfinite(sol.y[:, -1])) and _close(s, sol.y[:, -1]):
        return True
    # fallback: agree with the reference solver's own answer (RK45, rtol=atol=1e-10)
    ref = solve_ivp(f, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
    if ref.success and _close(s, ref.y[:, -1]):
        return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
