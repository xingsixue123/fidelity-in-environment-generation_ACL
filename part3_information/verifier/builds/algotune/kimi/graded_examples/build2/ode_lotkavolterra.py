import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float)
        initial = np.asarray(problem["y0"], dtype=float)
        if values.shape != (2,) or not np.all(np.isfinite(values)) or np.any(values <= 0.0):
            return False
        parameters = problem["params"]

        def dynamics(_time, state):
            prey, predator = state
            return (parameters["alpha"] * prey - parameters["beta"] * prey * predator,
                    parameters["delta"] * prey * predator - parameters["gamma"] * predator)

        result = solve_ivp(dynamics, (float(problem["t0"]), float(problem["t1"])), initial,
                           method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        return bool(np.allclose(values, result.y[:, -1], rtol=2e-5, atol=2e-6))
    except BaseException:
        return False
