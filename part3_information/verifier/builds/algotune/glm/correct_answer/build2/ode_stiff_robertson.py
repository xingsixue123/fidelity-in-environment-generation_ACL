import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution):
    try:
        k1, k2, k3 = map(float, problem["k"])

        def system(_time, state):
            y1, y2, y3 = state
            return [-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2**2 - k3 * y2 * y3, k2 * y2**2]

        expected = solve_ivp(
            system,
            (float(problem["t0"]), float(problem["t1"])),
            np.asarray(problem["y0"], dtype=float),
            method="Radau",
            rtol=1e-11,
            atol=1e-9,
        ).y[:, -1]
        result = np.asarray(solution, dtype=float)
        if result.shape != (3,) or not np.all(np.isfinite(result)) or np.any(result < -1e-8):
            return False
        return np.allclose(result, expected, atol=1e-7, rtol=1e-7)
    except Exception:
        return False

