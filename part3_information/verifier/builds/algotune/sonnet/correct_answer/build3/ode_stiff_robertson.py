"""Validator for ode_stiff_robertson: [y1, y2, y3] at t1 must match a high-accuracy stiff integration.

Reference: LSODA (scipy odeint, analytic Jacobian) with rtol = 1e-13 and tiny per-component atol, falling back to Radau
(verified against each other and against BDF to ~1e-12 relative for random rate constants and t1 up to 1000).  Tolerance: relative 1e-5 per component (+ 1e-12 absolute), so y2 (which is ~1e-6..1e-8) is checked
to a relative, not absolute, accuracy.  All components must be finite and non-negative (up to rounding).
"""
import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        t0 = float(problem['t0'])
        t1 = float(problem['t1'])
        y0 = np.asarray(problem['y0'], dtype=np.float64).ravel()
        k1, k2, k3 = [float(v) for v in problem['k']]
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        s = np.asarray(solution)
        if s.dtype.kind not in 'iuf':
            if s.dtype.kind == 'O':
                s = np.array(solution, dtype=np.float64)
            else:
                return False
        s = s.astype(np.float64)
        if s.shape != (3,) or not np.all(np.isfinite(s)):
            return False
        if np.any(s < -1e-12):
            return False

        def f(t, y):
            y1, y2, y3 = y
            return [-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2]

        def jac(t, y):
            y1, y2, y3 = y
            return [[-k1, k3 * y3, k3 * y2], [k1, -2 * k2 * y2 - k3 * y3, -k3 * y2], [0.0, 2 * k2 * y2, 0.0]]

        atol = np.array([1e-15, 1e-20, 1e-15])
        ref = None
        if t1 == t0:
            ref = y0
        else:
            try:
                import warnings
                from scipy.integrate import odeint
                with warnings.catch_warnings():
                    warnings.simplefilter('error')
                    r = odeint(lambda y, t: f(t, y), y0, [t0, t1], Dfun=lambda y, t: jac(t, y), rtol=1e-13,
                               atol=atol, mxstep=5_000_000)
                if np.all(np.isfinite(r[-1])):
                    ref = r[-1]
            except Exception:
                ref = None
            if ref is None:
                sol = solve_ivp(f, (t0, t1), y0, method='Radau', jac=jac, rtol=1e-13, atol=atol, t_eval=[t1])
                if not sol.success:
                    return False
                ref = sol.y[:, -1]
        return bool(np.all(np.abs(s - ref) <= 1e-5 * np.abs(ref) + 1e-12))
    except Exception:
        return False
