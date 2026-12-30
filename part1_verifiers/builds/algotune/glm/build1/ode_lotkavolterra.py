import numpy as np
from scipy.integrate import solve_ivp

from _validator_utils import finite_array, numeric_array


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != 2:
            return False
        result = numeric_array(solution)
        if result is None or result.shape != (2,) or not np.all(np.isfinite(result)) or np.any(result <= 0):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        params = problem["params"]

        def rhs(time, state):
            prey, predator = state
            return [params["alpha"] * prey - params["beta"] * prey * predator, params["delta"] * prey * predator - params["gamma"] * predator]

        reference = solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])), y0, method="RK45", rtol=1e-10, atol=1e-10)
        if not reference.success or reference.y.shape[1] == 0:
            return False
        expected = reference.y[:, -1]
        return bool(np.all(np.abs(result - expected) <= 1e-5 * np.maximum(1.0, np.abs(expected)) + 1e-7))
    except Exception:
        return False

