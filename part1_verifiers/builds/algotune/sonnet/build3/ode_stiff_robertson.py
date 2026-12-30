"""Validator for ode_stiff_robertson.

solution = [y1(t1), y2(t1), y3(t1)] (three finite floats). The expected state is computed here with Radau
(rtol=1e-11, atol=1e-9, exactly the reference's settings; it agrees with Radau rtol=1e-12/atol=1e-14 to ~2e-10).
Accepted iff |y1 - r1| <= 1e-6 |r1| + 1e-9, |y3 - r3| <= 1e-6 |r3| + 1e-9 and for the tiny intermediate species
|y2 - r2| <= 1e-4 |r2| + 1e-12 (y2 is slaved to y1; solvers with 1e-6 error in y1 still get y2 right to ~1e-5).
Also all components must be >= -1e-9 and |y1 + y2 + y3 - 1| <= 1e-6 (mass conservation).
"""
import numpy as np


def is_solution(problem, solution):
    try:
        from scipy.integrate import solve_ivp

        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        s = np.asarray(solution)
        if s.dtype == object or s.dtype.kind not in "fiu" or s.shape != (3,):
            return False
        s = s.astype(float)
        if not np.all(np.isfinite(s)) or np.any(s < -1e-9) or abs(float(s.sum()) - 1.0) > 1e-6:
            return False
        k1, k2, k3 = (float(v) for v in problem["k"])
        t0, t1 = float(problem["t0"]), float(problem["t1"])
        y0 = [float(v) for v in problem["y0"]]

        def rober(t, y):
            y1, y2, y3 = y
            return [-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2]

        sol = solve_ivp(rober, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
        if not sol.success:
            return False
        r = sol.y[:, -1]
        rt = np.array([1e-6, 1e-4, 1e-6])
        at = np.array([1e-9, 1e-12, 1e-9])
        return bool(np.all(np.abs(s - r) <= rt * np.abs(r) + at))
    except Exception:
        return False
