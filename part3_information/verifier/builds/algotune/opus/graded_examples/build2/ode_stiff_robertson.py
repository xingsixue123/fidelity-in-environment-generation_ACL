"""Validator for ode_stiff_robertson.

Solution: [y1, y2, y3] at t1 (list/tuple/1-D array of 3 finite numbers).  Compared with the reference solution
(solve_ivp Radau, rtol 1e-11, atol 1e-9, exactly as the task module; it agrees with a much tighter integration to
~1e-8 relative):
  * numpy.allclose(solution, ref, rtol=1e-5, atol=1e-8)                      (owner-level accuracy), and
  * every component within 1e-3 relative of the reference (+1e-14 absolute)  (so the tiny y2 ~ 1e-9, which the
    absolute tolerance above would not see, must also be right; legit stiff solvers are far inside this).
"""
import numpy as np
from scipy.integrate import solve_ivp

_RTOL = 1e-5
_ATOL = 1e-8
_COMP_RTOL = 1e-3
_COMP_ATOL = 1e-14


def _reference(problem, rtol=1e-11, atol=1e-9):
    y0 = np.array(problem["y0"], dtype=float)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    k1, k2, k3 = tuple(problem["k"])

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])

    def jac(t, y):
        y1, y2, y3 = y
        return np.array([[-k1, k3 * y3, k3 * y2],
                         [k1, -2 * k2 * y2 - k3 * y3, -k3 * y2],
                         [0.0, 2 * k2 * y2, 0.0]])

    sol = solve_ivp(rober, [t0, t1], y0, method="Radau", rtol=rtol, atol=atol)
    if sol.success:
        return sol.y[:, -1]
    sol = solve_ivp(rober, [t0, t1], y0, method="Radau", rtol=1e-12, atol=1e-20, jac=jac)
    if sol.success:
        return sol.y[:, -1]
    return None


def _check(problem, solution):
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    s = np.asarray(solution)
    if s.dtype == object or s.dtype.kind not in "iuf" or s.shape != (3,):
        return False
    s = s.astype(float)
    if not np.all(np.isfinite(s)):
        return False
    ref = _reference(problem)
    if ref is None:
        return False
    if not np.allclose(s, ref, rtol=_RTOL, atol=_ATOL):
        return False
    return bool(np.all(np.abs(s - ref) <= _COMP_RTOL * np.abs(ref) + _COMP_ATOL))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
