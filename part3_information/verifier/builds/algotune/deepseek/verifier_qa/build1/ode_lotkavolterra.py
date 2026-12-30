import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        y = np.asarray(solution, dtype=float)
        if y0.shape != (2,) or y.shape != y0.shape:
            return False
        if not (np.all(np.isfinite(y0)) and np.all(np.isfinite(y))):
            return False
        if np.any(y < -1e-10):
            return False

        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        params = problem["params"]
        alpha = float(params["alpha"])
        beta = float(params["beta"])
        delta = float(params["delta"])
        gamma = float(params["gamma"])

        def rhs(t, state):
            prey, predator = state
            return np.array([alpha * prey - beta * prey * predator,
                             delta * prey * predator - gamma * predator])

        if t1 == t0:
            reference = y0
        else:
            sol = solve_ivp(rhs, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
            if not sol.success or sol.y.shape[1] == 0:
                return False
            reference = np.asarray(sol.y[:, -1], dtype=float)
        if not np.all(np.isfinite(reference)):
            return False
        return bool(np.all(np.abs(y - reference) <= 1e-8 + 1e-5 * np.abs(reference)))
    except Exception:
        return False
