import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        answer = np.asarray(solution, dtype=float)
        if answer.shape != (3,) or not np.all(np.isfinite(answer)) or np.any(answer < 0):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        t0, t1 = float(problem["t0"]), float(problem["t1"])
        k1, k2, k3 = map(float, problem["k"])

        def robertson(time, state):
            y1, y2, y3 = state
            return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])

        result = solve_ivp(robertson, (t0, t1), y0, method="Radau", rtol=1e-11, atol=1e-9)
        if not result.success:
            return False
        reference = result.y[:, -1]
        return np.allclose(answer, reference, rtol=2e-4, atol=1e-7)
    except Exception:
        return False
