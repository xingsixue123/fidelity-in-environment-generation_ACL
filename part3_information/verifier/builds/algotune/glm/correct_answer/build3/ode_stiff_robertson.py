import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=float)
        rates = np.asarray(problem["k"], dtype=float)
        candidate = np.asarray(solution, dtype=float)
    except Exception:
        return False

    try:
        if y0.shape != (3,) or rates.shape != (3,) or candidate.shape != (3,):
            return False
        if not (np.isfinite(y0).all() and np.isfinite(rates).all() and np.isfinite(candidate).all()):
            return False
        if np.any(candidate < -1e-12) or t0 > t1:
            return False

        def derivative(time, state):
            y1, y2, y3 = state
            k1, k2, k3 = rates
            return [-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2**2 - k3 * y2 * y3, k2 * y2**2]

        result = solve_ivp(derivative, (t0, t1), y0, method="Radau", rtol=1e-10, atol=1e-10, t_eval=[t1])
        if not result.success:
            return False
        reference = result.y[:, -1]
        return bool(np.allclose(candidate, reference, rtol=1e-5, atol=1e-10))
    except Exception:
        return False
