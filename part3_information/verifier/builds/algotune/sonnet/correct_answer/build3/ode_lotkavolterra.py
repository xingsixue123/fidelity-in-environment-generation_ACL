"""Validator for ode_lotkavolterra: the state [x, y] at t1 must match a high-accuracy integration of the system.

Reference: DOP853 with rtol = atol = 1e-13.  Tolerance: rel 1e-5 + 5e-9 * (t1 - t0) (+ tiny abs), because the error of
the (RK45, rtol 1e-10) reference solver itself grows with the horizon; both populations must be finite and positive.
"""
import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        t0 = float(problem['t0'])
        t1 = float(problem['t1'])
        y0 = np.asarray(problem['y0'], dtype=np.float64).ravel()
        p = problem['params']
        a, b, d, g = float(p['alpha']), float(p['beta']), float(p['delta']), float(p['gamma'])
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        s = np.asarray(solution)
        if s.dtype.kind not in 'iuf':
            if s.dtype.kind == 'O':
                s = np.array(solution, dtype=np.float64)
            else:
                return False
        s = s.astype(np.float64)
        if s.shape != (2,) or not np.all(np.isfinite(s)):
            return False
        if s[0] <= 0 or s[1] <= 0:
            return False

        def f(t, y):
            return [a * y[0] - b * y[0] * y[1], d * y[0] * y[1] - g * y[1]]

        if t1 == t0:
            ref = y0
        else:
            sol = solve_ivp(f, (t0, t1), y0, method='DOP853', rtol=1e-13, atol=1e-13, t_eval=[t1])
            if not sol.success:
                return False
            ref = sol.y[:, -1]
        rtol = 1e-5 + 5e-9 * abs(t1 - t0)
        return bool(np.all(np.abs(s - ref) <= rtol * np.abs(ref) + 1e-9))
    except Exception:
        return False
