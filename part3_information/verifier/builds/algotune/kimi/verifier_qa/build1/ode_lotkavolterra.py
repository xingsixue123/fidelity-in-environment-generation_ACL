import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem["y0"], dtype=float)
        if type(solution) is not np.ndarray and not isinstance(solution, (list, tuple)):
            return False
        answer = np.asarray(solution, dtype=float)
        if answer.shape != y0.shape or not np.all(np.isfinite(answer)) or np.any(answer < 0.0):
            return False
        params = problem["params"]

        def dynamics(_, state):
            prey, predator = state
            return np.array([
                params["alpha"] * prey - params["beta"] * prey * predator,
                params["delta"] * prey * predator - params["gamma"] * predator,
            ])

        result = solve_ivp(dynamics, [problem["t0"], problem["t1"]], y0, method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        reference = result.y[:, -1]
        return bool(np.allclose(answer, reference, rtol=1e-5, atol=1e-8))
    except Exception:
        return False
