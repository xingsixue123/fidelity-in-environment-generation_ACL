"""Validator for the stiff Robertson chemical-kinetics final-state task."""
import numpy as np
from scipy.integrate import solve_ivp


def _reference_final_state(problem):
    y0 = np.asarray(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    k1, k2, k3 = (float(v) for v in problem["k"])

    def rhs(t, y):
        y1, y2, y3 = y
        return np.array([
            -k1 * y1 + k3 * y2 * y3,
            k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
            k2 * y2 ** 2,
        ])

    sol = solve_ivp(rhs, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9, t_eval=None)
    if not sol.success:
        return None
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        got = np.asarray(solution, dtype=float).reshape(-1)
        if got.shape != (3,) or not np.all(np.isfinite(got)):
            return False
        if np.any(got < -1e-12):
            return False

        ref = _reference_final_state(problem)
        if ref is None or not np.all(np.isfinite(ref)):
            return False
        tol = 1e-10 + 1e-4 * np.abs(ref)
        if not np.all(np.abs(got - ref) <= tol):
            return False
        # Conservation law y1 + y2 + y3 = 1.
        if abs(float(np.sum(got)) - 1.0) > 2e-4:
            return False
        return True
    except Exception:
        return False
