"""Validator for ode_stiff_robertson.

solution = [y1(t1), y2(t1), y3(t1)] (finite reals).  Compared with a high-accuracy BDF integration (analytic Jacobian, rtol 1e-12,
atol 1e-18; the reference Radau is within 1e-9 relative on every component, including the tiny y2): per component
|v_i - truth_i| <= 1e-5 |truth_i| + 1e-14.  The relative test on y2 (~1e-6) is deliberate: it rules out answers that drop y2.
"""
import numpy as np

_RTOL = 1e-5
_ATOL = 1e-14


def _check(problem, solution):
    from scipy.integrate import solve_ivp

    if isinstance(solution, (dict, str, bytes)) or solution is None:
        return False
    v = np.asarray(solution)
    if v.dtype == object or v.dtype.kind in "USVc":
        return False
    v = v.astype(float)
    if v.shape != (3,) or not np.all(np.isfinite(v)):
        return False
    k1, k2, k3 = (float(z) for z in problem["k"])
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = [float(z) for z in problem["y0"]]

    def f(t, y):
        return [-k1 * y[0] + k3 * y[1] * y[2],
                k1 * y[0] - k2 * y[1] ** 2 - k3 * y[1] * y[2],
                k2 * y[1] ** 2]

    def jac(t, y):
        return [[-k1, k3 * y[2], k3 * y[1]],
                [k1, -2 * k2 * y[1] - k3 * y[2], -k3 * y[1]],
                [0.0, 2 * k2 * y[1], 0.0]]

    sol = solve_ivp(f, [t0, t1], y0, method="BDF", rtol=1e-12, atol=1e-18, jac=jac)
    if not sol.success:
        return False
    truth = sol.y[:, -1]
    return bool(np.all(np.abs(v - truth) <= _RTOL * np.abs(truth) + _ATOL))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
