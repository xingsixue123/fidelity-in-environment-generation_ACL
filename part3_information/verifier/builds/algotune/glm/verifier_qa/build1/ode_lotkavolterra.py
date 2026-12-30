import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution):
    try:
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != 2:
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        if y0.shape != (2,):
            return False
        answer = np.asarray(solution, dtype=float)
        if answer.shape != (2,) or not np.isfinite(answer).all() or np.any(answer < 0.0):
            return False
        params = problem["params"]
        def rhs(t, state):
            x, y = state
            return [params["alpha"] * x - params["beta"] * x * y,
                    params["delta"] * x * y - params["gamma"] * y]
        reference = solve_ivp(rhs, (problem["t0"], problem["t1"]), y0, method="RK45", rtol=1e-10, atol=1e-10)
        if not reference.success:
            return False
        return bool(np.all(np.abs(answer - reference.y[:, -1]) <= 1e-8 + 1e-5 * np.abs(reference.y[:, -1])))
    except Exception:
        return False
