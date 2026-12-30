"""Validator for the Lotka--Volterra ODE final-state task."""
import numpy as np
from scipy.integrate import solve_ivp


def _reference_final_state(problem):
    y0 = np.asarray(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    params = problem["params"]
    alpha = params["alpha"]; beta = params["beta"]
    delta = params["delta"]; gamma = params["gamma"]

    def rhs(t, y):
        x, z = y
        return np.array([alpha * x - beta * x * z, delta * x * z - gamma * z])

    sol = solve_ivp(rhs, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10, t_eval=None)
    if not sol.success:
        return None
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        got = np.asarray(solution, dtype=float).reshape(-1)
        if got.shape != (2,) or not np.all(np.isfinite(got)):
            return False
        # Biologically meaningful populations must stay positive.
        if got[0] <= 0 or got[1] <= 0:
            return False

        ref = _reference_final_state(problem)
        if ref is None or not np.all(np.isfinite(ref)):
            return False
        tol = 1e-6 + 1e-4 * np.abs(ref)
        return bool(np.all(np.abs(got - ref) <= tol))
    except Exception:
        return False
