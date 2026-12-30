import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        parameters = problem["params"]
        alpha, beta, delta, gamma = (float(parameters[key]) for key in ("alpha", "beta", "delta", "gamma"))
        t0, t1 = float(problem["t0"]), float(problem["t1"])
        if y0.shape != (2,) or not np.all(np.isfinite(y0)) or not np.all(np.isfinite([t0, t1, alpha, beta, delta, gamma])) or t1 < t0:
            return False
        values = np.asarray(solution, dtype=float)
        if values.shape != (2,) or not np.all(np.isfinite(values)) or np.any(values <= 0):
            return False

        def derivative(_time, state):
            prey, predator = state
            return [alpha * prey - beta * prey * predator, delta * prey * predator - gamma * predator]

        reference = solve_ivp(derivative, (t0, t1), y0, method="DOP853", rtol=1e-10, atol=1e-10, t_eval=[t1])
        if not reference.success:
            return False
        expected = reference.y[:, -1]
        return bool(np.allclose(values, expected, rtol=1e-5, atol=1e-5))
    except Exception:
        return False
