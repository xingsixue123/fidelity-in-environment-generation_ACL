import numbers

import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) or len(solution) != 2:
            return False
        if not all((isinstance(value, numbers.Real) or isinstance(value, np.number)) and not isinstance(value, bool) for value in solution):
            return False
        answer = np.asarray(solution, dtype=float)
        initial = np.asarray(problem["y0"], dtype=float)
        if answer.shape != initial.shape or not np.all(np.isfinite(answer)) or np.any(answer < 0):
            return False
        params = problem["params"]

        def rhs(t, state):
            x_value, y_value = state
            return np.array([params["alpha"] * x_value - params["beta"] * x_value * y_value,
                             params["delta"] * x_value * y_value - params["gamma"] * y_value])
        result = solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])), initial, method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        reference = result.y[:, -1]
        return bool(np.all(np.abs(answer - reference) <= 1e-8 + 1e-5 * np.abs(reference)))
    except Exception:
        return False
