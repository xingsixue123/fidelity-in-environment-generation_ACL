import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float).ravel()
        params = problem["params"]

        def derivative(time, state):
            prey, predator = state
            return [params["alpha"] * prey - params["beta"] * prey * predator,
                    params["delta"] * prey * predator - params["gamma"] * predator]

        reference = solve_ivp(derivative, (float(problem["t0"]), float(problem["t1"])), np.asarray(problem["y0"], dtype=float), method="RK45", rtol=1e-10, atol=1e-10)
        if not reference.success or values.shape != (2,) or not np.all(np.isfinite(values)) or np.any(values < 0):
            return False
        return np.allclose(values, reference.y[:, -1], rtol=2e-7, atol=1e-8)
    except Exception:
        return False
