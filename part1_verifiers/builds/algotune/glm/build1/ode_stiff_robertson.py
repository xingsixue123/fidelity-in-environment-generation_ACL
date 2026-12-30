import numpy as np
from scipy.integrate import solve_ivp

from _validator_utils import numeric_array


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != 3:
            return False
        result = numeric_array(solution)
        if result is None or result.shape != (3,) or not np.all(np.isfinite(result)) or np.any(result < 0):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        k1, k2, k3 = map(float, problem["k"])

        def rhs(time, state):
            y1, y2, y3 = state
            return [-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2]

        reference = solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])), y0, method="Radau", rtol=1e-11, atol=1e-9)
        if not reference.success or reference.y.shape[1] == 0:
            return False
        expected = reference.y[:, -1]
        return bool(np.all(np.abs(result - expected) <= 1e-6 + 1e-5 * np.abs(expected)))
    except Exception:
        return False

