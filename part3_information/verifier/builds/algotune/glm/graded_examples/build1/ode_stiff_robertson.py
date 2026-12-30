import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float).ravel()
        k1, k2, k3 = map(float, problem["k"])

        def derivative(time, state):
            y1, y2, y3 = state
            return [-k1 * y1 + k3 * y2 * y3,
                    k1 * y1 - k2 * y2**2 - k3 * y2 * y3,
                    k2 * y2**2]

        reference = solve_ivp(derivative, (float(problem["t0"]), float(problem["t1"])), np.asarray(problem["y0"], dtype=float), method="Radau", rtol=1e-11, atol=1e-9)
        if not reference.success or values.shape != (3,) or not np.all(np.isfinite(values)) or np.any(values < 0):
            return False
        expected = reference.y[:, -1]
        return np.allclose(values, expected, rtol=2e-7, atol=1e-10)
    except Exception:
        return False
