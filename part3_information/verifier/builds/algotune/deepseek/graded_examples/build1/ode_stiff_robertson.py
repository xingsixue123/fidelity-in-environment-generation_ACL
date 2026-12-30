"""Validator for the stiff Robertson chemical-kinetics task."""
import numpy as np
from scipy.integrate import solve_ivp


def _reference_solution(problem):
    y0 = np.asarray(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    k = tuple(float(v) for v in problem["k"])

    def rhs(t, y):
        y1, y2, y3 = y
        k1, k2, k3 = k
        return np.array([
            -k1 * y1 + k3 * y2 * y3,
            k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
            k2 * y2 * y2,
        ])

    sol = solve_ivp(rhs, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9,
                    t_eval=None, dense_output=False)
    if not sol.success:
        return None
    return np.asarray(sol.y[:, -1], dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float)
        if values.shape != (3,):
            return False
        if not np.all(np.isfinite(values)):
            return False
        if np.any(values < -1e-12):
            return False
        ref = _reference_solution(problem)
        if ref is None or not np.all(np.isfinite(ref)):
            return False
        diff = np.abs(values - ref)
        allowed = 1e-8 + 1e-4 * np.abs(ref)
        return bool(np.all(diff <= allowed))
    except Exception:
        return False
