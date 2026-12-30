import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        submitted = np.asarray(solution, dtype=float)
        if submitted.shape != (3,) or not np.all(np.isfinite(submitted)):
            return False
        k1, k2, k3 = (float(value) for value in problem["k"])
        def rhs(t, state):
            y1, y2, y3 = state
            return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])
        result = solve_ivp(rhs, [float(problem["t0"]), float(problem["t1"])], np.asarray(problem["y0"], dtype=float), method="Radau", rtol=1e-11, atol=1e-9, max_step=np.inf)
        if not result.success:
            return False
        return bool(np.allclose(submitted, result.y[:, -1], rtol=1e-5, atol=1e-10))
    except Exception:
        return False
