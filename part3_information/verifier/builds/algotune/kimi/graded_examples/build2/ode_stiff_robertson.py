import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float)
        initial = np.asarray(problem["y0"], dtype=float)
        rates = tuple(float(value) for value in problem["k"])
        if values.shape != (3,) or not np.all(np.isfinite(values)) or np.any(values < -1e-8):
            return False
        if not np.isclose(np.sum(values), np.sum(initial), rtol=2e-6, atol=2e-7):
            return False

        def dynamics(_time, state):
            first, second, third = state
            rate1, rate2, rate3 = rates
            return (-rate1 * first + rate3 * second * third,
                    rate1 * first - rate2 * second ** 2 - rate3 * second * third,
                    rate2 * second ** 2)

        result = solve_ivp(dynamics, (float(problem["t0"]), float(problem["t1"])), initial,
                           method="Radau", rtol=1e-11, atol=1e-9)
        if not result.success:
            return False
        return bool(np.allclose(values, result.y[:, -1], rtol=2e-5, atol=2e-7))
    except BaseException:
        return False
