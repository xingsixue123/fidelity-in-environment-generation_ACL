import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem["y0"], dtype=float)
        params = problem["params"]

        def system(time, state):
            prey, predator = state
            return np.array([
                params["alpha"] * prey - params["beta"] * prey * predator,
                params["delta"] * prey * predator - params["gamma"] * predator,
            ])

        result = solve_ivp(system, (float(problem["t0"]), float(problem["t1"])), y0, method="RK45", rtol=1e-10, atol=1e-10)
        reference = result.y[:, -1]
        values = np.asarray(solution, dtype=float)
        if values.shape != reference.shape or not np.all(np.isfinite(values)) or np.any(values <= 0):
            return False
        return bool(np.all(np.abs(values - reference) <= 1e-5 * (1e-8 + np.abs(reference))))
    except Exception:
        return False
