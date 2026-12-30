"""Validator for ode_lotkavolterra.

solution = [x(t1), y(t1)] (list / array of 2 finite reals).  Compared to a high-accuracy DOP853 integration
(rtol = atol = 1e-12; the reference RK45 at rtol 1e-10 is within ~3e-7 relative of it even for t1 = 500):
|v_i - truth_i| <= 1e-5 |truth_i| + 1e-9.  Both populations must be strictly positive.
"""
import numpy as np

_RTOL = 1e-5
_ATOL = 1e-9


def _check(problem, solution):
    from scipy.integrate import solve_ivp

    if isinstance(solution, (dict, str, bytes)) or solution is None:
        return False
    v = np.asarray(solution)
    if v.dtype == object or v.dtype.kind in "USVc":
        return False
    v = v.astype(float)
    if v.shape != (2,) or not np.all(np.isfinite(v)) or np.any(v <= 0):
        return False
    pr = problem["params"]
    a, b, d, g = (float(pr[k]) for k in ("alpha", "beta", "delta", "gamma"))
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = [float(z) for z in problem["y0"]]

    def f(t, y):
        return [a * y[0] - b * y[0] * y[1], d * y[0] * y[1] - g * y[1]]

    sol = solve_ivp(f, [t0, t1], y0, method="DOP853", rtol=1e-12, atol=1e-12)
    if not sol.success:
        return False
    truth = sol.y[:, -1]
    return bool(np.all(np.abs(v - truth) <= _RTOL * np.abs(truth) + _ATOL))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
