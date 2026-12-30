import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        candidate = np.asarray(solution, dtype=float)
        if candidate.shape != (3,) or not np.all(np.isfinite(candidate)):
            return False
        rates = tuple(problem["k"])

        def dynamics(_, state):
            first, second, third = state
            k1, k2, k3 = rates
            return [-k1 * first + k3 * second * third,
                    k1 * first - k2 * second ** 2 - k3 * second * third,
                    k2 * second ** 2]

        result = solve_ivp(dynamics, (float(problem["t0"]), float(problem["t1"])), np.asarray(problem["y0"], dtype=float),
                           method="Radau", rtol=1e-11, atol=1e-9)
        if not result.success:
            return False
        return bool(np.allclose(candidate, result.y[:, -1], rtol=2e-5, atol=1e-9))
    except Exception:
        return False
