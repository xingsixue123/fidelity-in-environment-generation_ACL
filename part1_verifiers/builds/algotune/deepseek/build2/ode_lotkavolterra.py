import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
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
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        if y0.shape != (2,) or not np.all(np.isfinite(y0)):
            return False
        value = np.asarray(solution, dtype=float)
        if value.shape != (2,) or not np.all(np.isfinite(value)):
            return False
        if np.any(value <= 0):
            return False
        reference = _reference(problem)
        if reference is None:
            return False
        tolerance = 2e-5 * np.maximum(1.0, np.abs(reference)) + 1e-7
        return bool(np.all(np.abs(value - reference) <= tolerance))
    except Exception:
        return False
