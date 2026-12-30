import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) and type(solution) is not np.ndarray:
            return False
        raw = np.asarray(solution)
        initial = np.asarray(problem["y0"], dtype=float)
        if raw.shape != initial.shape or raw.dtype.kind not in "biuf":
            return False
        candidate = np.asarray(raw, dtype=float)
        if not np.all(np.isfinite(candidate)) or np.any(candidate < 0.0):
            return False
        parameters = problem["params"]

        def dynamics(_, state):
            prey, predator = state
            return np.asarray([
                parameters["alpha"] * prey - parameters["beta"] * prey * predator,
                parameters["delta"] * prey * predator - parameters["gamma"] * predator,
            ])

        result = solve_ivp(dynamics, [problem["t0"], problem["t1"]], initial, method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        reference = result.y[:, -1]
        return bool(np.all(np.abs(candidate - reference) <= 1e-8 + 1e-5 * np.abs(reference)))
    except Exception:
        return False
