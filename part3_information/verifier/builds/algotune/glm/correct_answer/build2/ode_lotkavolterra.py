import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution):
    try:
        parameters = problem["params"]
        alpha = float(parameters["alpha"])
        beta = float(parameters["beta"])
        delta = float(parameters["delta"])
        gamma = float(parameters["gamma"])

        def system(_time, state):
            prey, predator = state
            return [alpha * prey - beta * prey * predator, delta * prey * predator - gamma * predator]

        expected = solve_ivp(
            system,
            (float(problem["t0"]), float(problem["t1"])),
            np.asarray(problem["y0"], dtype=float),
            method="DOP853",
            rtol=1e-10,
            atol=1e-10,
        ).y[:, -1]
        result = np.asarray(solution, dtype=float)
        if result.shape != (2,) or not np.all(np.isfinite(result)) or np.any(result < -1e-8):
            return False
        return np.allclose(result, expected, atol=1e-7, rtol=1e-7)
    except Exception:
        return False

