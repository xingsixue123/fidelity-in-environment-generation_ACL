"""Validator for ode_lotkavolterra.

solution = [x(t1), y(t1)] (two finite floats, both strictly positive). The true state at t1 is computed here with
DOP853 at rtol = atol = 1e-13 (agrees with a 3e-14 run to ~1e-9 even for t1 = 1000). Accepted iff for both
components |answer - truth| <= 1e-6 * max(1, |truth|). Because the reference itself (RK45, rtol=atol=1e-10) drifts
with t1 (about 1e-9 at t1=10, 1e-7 at 200, 7e-6 at 1000) the tolerance is widened, only if needed, to
5 x the reference's own error, so reference-quality answers are always accepted.
"""
import numpy as np


def _rhs_factory(params):
    a, b, d, g = (float(params[k]) for k in ("alpha", "beta", "delta", "gamma"))

    def f(t, y):
        x, p = y
        return [a * x - b * x * p, d * x * p - g * p]

    return f


def is_solution(problem, solution):
    try:
        from scipy.integrate import solve_ivp

        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        s = np.asarray(solution)
        if s.dtype == object or s.dtype.kind not in "fiu" or s.shape != (2,):
            return False
        s = s.astype(float)
        if not np.all(np.isfinite(s)) or np.any(s <= 0):
            return False
        t0, t1 = float(problem["t0"]), float(problem["t1"])
        y0 = [float(v) for v in problem["y0"]]
        f = _rhs_factory(problem["params"])
        truth = solve_ivp(f, [t0, t1], y0, method="DOP853", rtol=1e-13, atol=1e-13)
        if not truth.success:
            return False
        tr = truth.y[:, -1]
        err = np.abs(s - tr)
        tol = 1e-6 * np.maximum(1.0, np.abs(tr))
        if np.all(err <= tol):
            return True
        ref = solve_ivp(f, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
        if not ref.success:
            return False
        tol = np.maximum(tol, 5.0 * np.abs(ref.y[:, -1] - tr))
        return bool(np.all(err <= tol))
    except Exception:
        return False
