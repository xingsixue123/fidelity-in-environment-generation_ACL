import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        answer = np.asarray(solution, dtype=float)
        if answer.shape != (2,) or not np.all(np.isfinite(answer)) or np.any(answer < 0):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        t0, t1 = float(problem["t0"]), float(problem["t1"])
        parameters = problem["params"]

        def lotka_volterra(time, state):
            prey, predator = state
            return np.array([
                parameters["alpha"] * prey - parameters["beta"] * prey * predator,
                parameters["delta"] * prey * predator - parameters["gamma"] * predator,
            ])

        result = solve_ivp(lotka_volterra, (t0, t1), y0, method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        reference = result.y[:, -1]
        return np.allclose(answer, reference, rtol=2e-5, atol=1e-6)
    except Exception:
        return False
