import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem["y0"], dtype=float)
        k1, k2, k3 = problem["k"]

        def system(time, state):
            y1, y2, y3 = state
            return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])

        result = solve_ivp(system, (float(problem["t0"]), float(problem["t1"])), y0, method="Radau", rtol=1e-11, atol=1e-9)
        reference = result.y[:, -1]
        values = np.asarray(solution, dtype=float)
        if values.shape != reference.shape or not np.all(np.isfinite(values)) or np.any(values < 0):
            return False
        return bool(np.all(np.abs(values - reference) <= 1e-4 * (1e-9 + np.abs(reference))))
    except Exception:
        return False
