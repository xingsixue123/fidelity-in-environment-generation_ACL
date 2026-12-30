import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        candidate = np.asarray(solution, dtype=float)
        if candidate.shape != (2,) or not np.all(np.isfinite(candidate)) or np.any(candidate <= 0):
            return False
        parameters = problem["params"]

        def dynamics(_, state):
            prey, predator = state
            return [parameters["alpha"] * prey - parameters["beta"] * prey * predator,
                    parameters["delta"] * prey * predator - parameters["gamma"] * predator]

        result = solve_ivp(dynamics, (float(problem["t0"]), float(problem["t1"])), np.asarray(problem["y0"], dtype=float),
                           method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        return bool(np.allclose(candidate, result.y[:, -1], rtol=2e-6, atol=2e-8))
    except Exception:
        return False
