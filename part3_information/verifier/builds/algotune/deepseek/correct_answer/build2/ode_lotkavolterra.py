import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=float).reshape(-1)
        params = problem["params"]
        alpha = float(params["alpha"])
        beta = float(params["beta"])
        delta = float(params["delta"])
        gamma = float(params["gamma"])

        values = np.asarray(solution, dtype=float).reshape(-1)
        if values.size != 2 or not np.all(np.isfinite(values)):
            return False
        if np.any(values < -1e-8):
            return False

        def rhs(t, y):
            return np.array(
                [
                    alpha * y[0] - beta * y[0] * y[1],
                    delta * y[0] * y[1] - gamma * y[1],
                ]
            )

        if t0 == t1:
            reference = y0
        else:
            solution_ivp = solve_ivp(
                rhs,
                [t0, t1],
                y0,
                method="DOP853",
                rtol=1e-12,
                atol=1e-13,
                t_eval=[t1],
            )
            if not solution_ivp.success:
                return False
            reference = solution_ivp.y[:, -1]

        return bool(np.all(np.abs(values - reference) <= 1e-4 * np.abs(reference) + 1e-6))
    except Exception:
        return False
