"""Validator for ode_stiff_robertson: the state [y1, y2, y3] at t1.

Compared with the reference computation (Radau, rtol=1e-11, atol=1e-9; checked against rtol=1e-13/atol=1e-18
solutions: the reference is accurate to ~1e-9 relative for all components) with 1e-6 relative tolerance
(+1e-13 absolute, y2 is tiny). Also finite, non-negative (up to round-off) and mass conserving (y1+y2+y3 = 1)."""
import numpy as np
from scipy.integrate import solve_ivp

RTOL = 1e-6
ATOL = 1e-13


def is_solution(problem, solution):
    try:
        y0 = np.asarray(problem['y0'], dtype=np.float64)
        t0, t1 = float(problem['t0']), float(problem['t1'])
        k1, k2, k3 = (float(v) for v in problem['k'])
        s = np.asarray(solution)
        if s.dtype.kind not in 'fiu':
            return False
        s = s.astype(np.float64)
        if s.shape != (3,) or not np.all(np.isfinite(s)):
            return False
        if np.any(s < -1e-12) or abs(s.sum() - y0.sum()) > 1e-6:
            return False

        def rober(t, y):
            y1, y2, y3 = y
            return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])
        ref = solve_ivp(rober, [t0, t1], y0, method='Radau', rtol=1e-11, atol=1e-9).y[:, -1]
        return bool(np.all(np.abs(s - ref) <= RTOL * np.abs(ref) + ATOL))
    except Exception:
        return False
