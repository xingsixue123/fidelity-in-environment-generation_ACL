import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float)
        initial = np.asarray(problem["y0"], dtype=float)
        if values.shape != (2,) or initial.shape != (2,):
            return False
        if not np.all(np.isfinite(values)) or np.any(values <= 0):
            return False
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        params = problem["params"]

        def dynamics(_, state):
            prey, predator = state
            return [
                params["alpha"] * prey - params["beta"] * prey * predator,
                params["delta"] * prey * predator - params["gamma"] * predator,
            ]

        result = solve_ivp(dynamics, (t0, t1), initial, method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        expected = result.y[:, -1]
        return bool(np.allclose(values, expected, rtol=1e-6, atol=1e-8))
    except BaseException:
        return False
