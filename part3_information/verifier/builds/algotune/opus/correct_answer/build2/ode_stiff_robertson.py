"""Validator for the ode_stiff_robertson task: state [y1, y2, y3] at t1.

The submission is compared with the reference integration (Radau, rtol = 1e-11, atol = 1e-9, exactly as the
reference solve), whose error against far tighter integrations is <= 1e-9 relative for every component over
t1 in [1, 1e6]. Per component:  |y_i - y_ref_i| <= 1e-6 * |y_ref_i| + 1e-11.
The small absolute term only matters for the tiny intermediate concentration y2 (~1e-5 .. 1e-8) and is far below
the reference's own atol (1e-9). Values must be finite and non-negative (up to the same absolute slack).
"""
import numbers

import numpy as np
from scipy.integrate import solve_ivp

_RTOL = 1e-6
_ATOL = 1e-11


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
    if a.shape != (3,) or not np.all(np.isfinite(a)):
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
    k1, k2, k3 = (float(v) for v in problem["k"])
    s = _as_state(solution)
    if s is None or y0.shape != (3,):
        return False
    if np.any(s < -_ATOL):
        return False

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])

    if t1 == t0:
        ref = y0.copy()
    else:
        sol = solve_ivp(rober, (t0, t1), y0, method="Radau", rtol=1e-11, atol=1e-9)
        if not sol.success:
            return False
        ref = sol.y[:, -1]
    return bool(np.all(np.abs(s - ref) <= _RTOL * np.abs(ref) + _ATOL))
