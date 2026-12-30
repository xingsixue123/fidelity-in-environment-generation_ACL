"""Validator for the ode_lotkavolterra task.

Accepted: an array-like of 2 finite, strictly positive floats [x(t1), y(t1)] close to the true solution.
The true solution is computed with scipy DOP853 at rtol = atol = 1e-12 (>= 100x more accurate than the
reference's RK45 at 1e-10). Because the system is periodic, errors are measured relative to the size of the orbit
(S_i = max_t |y_i(t)| along the trajectory) and the tolerance grows with the horizon like the phase error of any
fixed-tolerance integrator:
    |y_i - y*_i| <= tol(T) * S_i,   tol(T) = max(1e-6, 1e-11 * T^2),  T = t1 - t0.
(The reference's own error is ~1e-12 T^2 in these units, i.e. >= 10x inside the tolerance.)
"""
import numpy as np
from scipy.integrate import solve_ivp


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
    prm = problem["params"]
    alpha, beta, delta, gamma = (float(prm["alpha"]), float(prm["beta"]), float(prm["delta"]),
                                 float(prm["gamma"]))
    y = _real_array(solution)
    if y is None or y.shape != (2,):
        return False
    if not np.all(y > 0):
        return False
    if t1 == t0:
        return bool(np.all(np.abs(y - y0) <= 1e-12 * np.maximum(1.0, np.abs(y0))))

    def f(t, z):
        return np.array([alpha * z[0] - beta * z[0] * z[1], delta * z[0] * z[1] - gamma * z[1]])

    def jac(t, z):
        return np.array([[alpha - beta * z[1], -beta * z[0]], [delta * z[1], delta * z[0] - gamma]])

    sol = solve_ivp(f, [t0, t1], y0, method="DOP853", rtol=1e-12, atol=1e-12)
    if not sol.success:
        return False
    ref = sol.y[:, -1]
    scale = np.max(np.abs(sol.y), axis=1)
    T = abs(t1 - t0)
    tol = max(1e-6, 1e-11 * T * T)
    return bool(np.all(np.abs(y - ref) <= tol * scale))
