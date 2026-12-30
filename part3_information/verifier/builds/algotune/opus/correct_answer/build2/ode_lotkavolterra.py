"""Validator for the ode_lotkavolterra task: state [x, y] at t1.

The submission is compared with a high-accuracy integration (DOP853, rtol = atol = 1e-12; about 100x more
accurate than the reference RK45 rtol = atol = 1e-10 integration and cheaper to run). Integration error of
any method grows with the horizon (the reference itself is ~2e-6 off at t1 = 1000 and ~3e-5 at t1 = 4000), so the
allowed relative error is
    tol = max(1e-6, 2e-5 * (T / 1000)^2),   T = t1 - t0,
which is roughly 10x the reference's own error. If that fails, the answer is still accepted when its error is at
most 5x the error of the reference integration on this very instance. Populations must be finite and > 0.
"""
import math
import numbers

import numpy as np
from scipy.integrate import solve_ivp

_BASE_RTOL = 1e-6
_GROWTH = 2e-5          # tolerance at T = 1000, growing like T^2
_ATOL = 1e-10
_REF_FACTOR = 5.0


def _as_state(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if a.shape != (2,) or not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = np.asarray(problem["y0"], dtype=np.float64)
    prm = problem["params"]
    alpha, beta, delta, gamma = (float(prm["alpha"]), float(prm["beta"]),
                                 float(prm["delta"]), float(prm["gamma"]))
    s = _as_state(solution)
    if s is None or y0.shape != (2,):
        return False
    if not np.all(s > 0):
        return False                                    # populations must stay positive

    def f(t, y):
        return [alpha * y[0] - beta * y[0] * y[1], delta * y[0] * y[1] - gamma * y[1]]

    if t1 == t0:
        truth = y0.copy()
    else:
        sol = solve_ivp(f, (t0, t1), y0, method="DOP853", rtol=1e-12, atol=1e-12)
        if not sol.success:
            return False
        truth = sol.y[:, -1]
    T = abs(t1 - t0)
    tol = max(_BASE_RTOL, _GROWTH * (T / 1000.0) ** 2)
    err = np.abs(s - truth)
    scale = np.abs(truth)
    if np.all(err <= tol * scale + _ATOL):
        return True
    # fallback: as accurate as (5x) the reference integration on this instance
    ref = solve_ivp(f, (t0, t1), y0, method="RK45", rtol=1e-10, atol=1e-10)
    if not ref.success:
        return False
    ref_err = float(np.max(np.abs(ref.y[:, -1] - truth) / np.maximum(scale, 1e-300)))
    if not math.isfinite(ref_err):
        return False
    return bool(np.all(err <= _REF_FACTOR * ref_err * scale + _ATOL))
