"""Validator for ode_stiff_robertson.

Accept iff the answer is a sequence/array of exactly 3 finite numbers [y1, y2, y3] that matches the
benchmark reference solution at t1 (solve_ivp Radau, rtol=1e-11, atol=1e-9, recomputed here)
element-wise with |sol - ref| <= 1e-8 + 1e-5 * |ref|.
"""
import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def _reference(problem):
    from scipy.integrate import solve_ivp

    y0 = np.array(problem["y0"], dtype=float)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    k1, k2, k3 = (float(v) for v in tuple(problem["k"]))

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])

    sol = solve_ivp(rober, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
    if not sol.success:
        return None
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        try:
            y = np.asarray(solution)
        except Exception:
            return False
        if y.dtype.kind not in "iuf" or y.shape != (3,):
            return False
        y = y.astype(float)
        if not np.all(np.isfinite(y)):
            return False
        ref = _reference(problem)
        if ref is None:
            return False
        return bool(np.all(np.abs(y - ref) <= _ATOL + _RTOL * np.abs(ref)))
    except Exception:
        return False
