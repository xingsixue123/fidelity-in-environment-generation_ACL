"""Validator for the ode_stiff_robertson task.

Accepted: an array-like of 3 finite floats [y1, y2, y3](t1) matching the true solution componentwise:
    |y_i - y*_i| <= 1e-6 |y*_i| + 1e-12
(relative accuracy 1e-6; the absolute term, 1000x tighter than the reference's atol=1e-9, only matters for the
tiny y2 at late times, whose accuracy is limited by the absolute tolerance of standard stiff solvers: e.g. LSODA
at the reference's rtol=1e-11/atol=1e-9 is off by 5e-13 absolute = 5e-6 relative in y2 at t=1e5).
The true solution is computed with scipy LSODA (analytic Jacobian, rtol = 1e-12, atol = 1e-14), which agrees
with a Radau rtol=1e-13/atol=1e-16 solution to <= 4e-10 relative; the reference (Radau, rtol=1e-11, atol=1e-9)
is within ~1e-9 relative, so the tolerance has a >= 1000x margin for it.
"""
import numpy as np
from scipy.integrate import solve_ivp

RTOL = 1e-6
ATOL = 1e-12


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    y0 = np.asarray(problem["y0"], dtype=np.float64)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    k1, k2, k3 = (float(v) for v in problem["k"])
    y = _real_array(solution)
    if y is None or y.shape != (3,):
        return False
    if t1 == t0:
        ref = y0
    else:
        def f(t, z):
            return np.array([-k1 * z[0] + k3 * z[1] * z[2],
                             k1 * z[0] - k2 * z[1] ** 2 - k3 * z[1] * z[2],
                             k2 * z[1] ** 2])

        def jac(t, z):
            return np.array([[-k1, k3 * z[2], k3 * z[1]],
                             [k1, -2.0 * k2 * z[1] - k3 * z[2], -k3 * z[1]],
                             [0.0, 2.0 * k2 * z[1], 0.0]])

        sol = solve_ivp(f, [t0, t1], y0, method="LSODA", rtol=1e-12, atol=1e-14, jac=jac)
        if not sol.success:
            sol = solve_ivp(f, [t0, t1], y0, method="Radau", rtol=1e-12, atol=1e-14, jac=jac)
            if not sol.success:
                return False
        ref = sol.y[:, -1]
    return bool(np.all(np.abs(y - ref) <= RTOL * np.abs(ref) + ATOL))
