import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        submitted = np.asarray(solution, dtype=float)
        if submitted.shape != (2,) or not np.all(np.isfinite(submitted)) or np.any(submitted <= 0.0):
            return False
        params = problem["params"]
        alpha, beta = float(params["alpha"]), float(params["beta"])
        delta, gamma = float(params["delta"]), float(params["gamma"])
        def rhs(t, state):
            prey, predator = state
            return np.array([alpha * prey - beta * prey * predator, delta * prey * predator - gamma * predator])
        result = solve_ivp(rhs, [float(problem["t0"]), float(problem["t1"])], np.asarray(problem["y0"], dtype=float), method="RK45", rtol=1e-10, atol=1e-10)
        if not result.success:
            return False
        return bool(np.allclose(submitted, result.y[:, -1], rtol=1e-5, atol=1e-8))
    except Exception:
        return False
