"""Validator for the Lotka-Volterra ODE task."""
import numpy as np
from scipy.integrate import solve_ivp


def _reference_solution(problem):
    y0 = np.asarray(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    params = problem["params"]

    def rhs(t, y):
        x, z = y
        return np.array([
            params["alpha"] * x - params["beta"] * x * z,
            params["delta"] * x * z - params["gamma"] * z,
        ])

    sol = solve_ivp(rhs, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10,
                    t_eval=None, dense_output=False)
    if not sol.success:
        return None
    return np.asarray(sol.y[:, -1], dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float)
        if values.shape != (2,):
            return False
        if not np.all(np.isfinite(values)):
            return False
        ref = _reference_solution(problem)
        if ref is None or not np.all(np.isfinite(ref)):
            return False
        diff = np.abs(values - ref)
        allowed = 1e-8 + 1e-4 * np.abs(ref)
        return bool(np.all(diff <= allowed))
    except Exception:
        return False
