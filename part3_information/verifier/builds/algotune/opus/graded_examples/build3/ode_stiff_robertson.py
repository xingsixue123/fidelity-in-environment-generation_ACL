"""Validator for ode_stiff_robertson.

Accepted iff the answer is a sequence of 3 finite real numbers [y1, y2, y3] matching the state at t1 computed like
the reference (scipy solve_ivp Radau, rtol = 1e-11, atol = 1e-9) within |sol - ref| <= 1e-5 |ref| + 1e-8.
"""
import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def _reference(problem):
    from scipy.integrate import solve_ivp
    y0 = np.array(problem["y0"], dtype=np.float64)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    k1, k2, k3 = (float(v) for v in problem["k"])

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])

    sol = solve_ivp(rober, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
    if not sol.success:
        return None
    return sol.y[:, -1]


def _vector(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf" or a.shape != (n,):
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    y = _vector(solution, 3)
    if y is None:
        return False
    ref = _reference(problem)
    if ref is None:
        return False
    return bool(np.all(np.abs(y - ref) <= _RTOL * np.abs(ref) + _ATOL))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
