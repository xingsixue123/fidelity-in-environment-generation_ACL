"""Validator for the ode_stiff_robertson task.

Solution: [y1(t1), y2(t1), y3(t1)] (finite numbers).  It is compared componentwise with an accurate
solution (Radau with the reference tolerances rtol=1e-11, atol=1e-9, plus the analytic Jacobian; its error
is ~1e-9 relative) using |s - r| <= ATOL + RTOL*|r|.  ATOL is tiny so that the small species y2 (~1e-8..1e-5)
is checked in the relative sense as well.
"""
import numbers

import numpy as np
from scipy.integrate import solve_ivp

RTOL = 1e-5
ATOL = 1e-11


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


def _close(s, r):
    return bool(np.all(np.abs(s - r) <= ATOL + RTOL * np.abs(r)))


def _check(problem, solution):
    y0 = np.asarray(problem["y0"], dtype=np.float64)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    k1, k2, k3 = (float(v) for v in problem["k"])
    s = _real_array(solution)
    if s is None or s.shape != (3,) or not np.all(np.isfinite(s)):
        return False
    if t1 == t0:
        return _close(s, y0)

    def f(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3, k2 * y2 * y2])

    def jac(t, y):
        y1, y2, y3 = y
        return np.array([[-k1, k3 * y3, k3 * y2],
                         [k1, -2.0 * k2 * y2 - k3 * y3, -k3 * y2],
                         [0.0, 2.0 * k2 * y2, 0.0]])

    ref = solve_ivp(f, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9, jac=jac)
    if ref.success and np.all(np.isfinite(ref.y[:, -1])) and _close(s, ref.y[:, -1]):
        return True
    # fallback: exactly the reference configuration (finite-difference Jacobian)
    ref2 = solve_ivp(f, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
    if ref2.success and _close(s, ref2.y[:, -1]):
        return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
