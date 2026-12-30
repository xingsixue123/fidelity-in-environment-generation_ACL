import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        parameters = problem["params"]
        alpha = float(parameters["alpha"])
        beta = float(parameters["beta"])
        delta = float(parameters["delta"])
        gamma = float(parameters["gamma"])
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=float)
        candidate = np.asarray(solution, dtype=float)
    except Exception:
        return False

    try:
        if y0.shape != (2,) or candidate.shape != (2,):
            return False
        if not (np.isfinite(y0).all() and np.isfinite(candidate).all()):
            return False
        if np.any(candidate <= 0):
            return False
        if t0 > t1:
            return False

        def derivative(time, state):
            prey, predator = state
            return [alpha * prey - beta * prey * predator, delta * prey * predator - gamma * predator]

        result = solve_ivp(
            derivative,
            (t0, t1),
            y0,
            method="DOP853",
            rtol=1e-10,
            atol=1e-10,
            t_eval=[t1],
        )
        if not result.success:
            return False
        reference = result.y[:, -1]
        return bool(np.allclose(candidate, reference, rtol=1e-5, atol=1e-6))
    except Exception:
        return False
