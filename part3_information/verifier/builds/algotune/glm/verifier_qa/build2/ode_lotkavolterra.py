import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution):
    try:
        y0 = np.asarray(problem["y0"], dtype=float)
        if not isinstance(solution, list) or len(solution) != 2:
            return False
        answer = np.asarray(solution, dtype=float)
        if answer.shape != (2,) or not np.all(np.isfinite(answer)) or np.any(answer < 0):
            return False
        params = problem["params"]
        def rhs(t, y):
            x, predator = y
            return [params["alpha"] * x - params["beta"] * x * predator,
                    params["delta"] * x * predator - params["gamma"] * predator]
        result = solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])), y0, method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        reference = result.y[:, -1]
        return bool(np.all(np.abs(answer - reference) <= 1e-8 + 1e-5 * np.abs(reference)))
    except Exception:
        return False
