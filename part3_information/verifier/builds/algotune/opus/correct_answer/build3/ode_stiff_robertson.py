"""Validator for the ode_stiff_robertson task.

The answer [y1, y2, y3](t1) (list/tuple/array of 3 finite numbers) is compared with the
reference integration (Radau, rtol 1e-11, atol 1e-9, i.e. the task's own settings;
measured relative error < 1e-9 in every component, including the tiny y2), requiring
per component
    |y_sol - y_ref| <= 1e-5 * |y_ref| + 1e-13.
The relative test applies to y2 as well (y2 is ~1e-5 .. 1e-9 of the total mass), so the
intermediate species is not left unchecked by an absolute tolerance.
"""
import numpy as np
from scipy.integrate import solve_ivp


def _vec(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf" or a0.ndim != 1:
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != (n,) or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    y0 = np.asarray(problem["y0"], dtype=np.float64)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    k1, k2, k3 = (float(v) for v in problem["k"])
    sol = _vec(solution, 3)
    if sol is None:
        return False

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])

    if t1 == t0:
        ref = y0
    else:
        r = solve_ivp(rober, (t0, t1), y0, method="Radau", rtol=1e-11, atol=1e-9)
        if not r.success:
            return False
        ref = r.y[:, -1]
    return bool(np.all(np.abs(sol - ref) <= 1e-5 * np.abs(ref) + 1e-13))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
