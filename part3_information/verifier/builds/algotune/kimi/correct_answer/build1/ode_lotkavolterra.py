import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        actual = np.asarray(solution, dtype=float)
        if actual.shape != (2,) or not np.all(np.isfinite(actual)) or np.any(actual <= 0.0):
            return False
        params = problem["params"]
        alpha = float(params["alpha"])
        beta = float(params["beta"])
        delta = float(params["delta"])
        gamma = float(params["gamma"])

        def rhs(t, y):
            return [alpha * y[0] - beta * y[0] * y[1],
                    delta * y[0] * y[1] - gamma * y[1]]

        result = solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])),
                           np.asarray(problem["y0"], dtype=float), method="DOP853",
                           rtol=1e-11, atol=1e-11, t_eval=[float(problem["t1"])])
        if not result.success:
            return False
        expected = result.y[:, -1]
        return bool(np.allclose(actual, expected, rtol=2e-5, atol=2e-7))
    except Exception:
        return False
