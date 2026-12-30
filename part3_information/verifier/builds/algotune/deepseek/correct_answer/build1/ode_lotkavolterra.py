import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=float).ravel()
        params = problem["params"]
        alpha = float(params["alpha"])
        beta = float(params["beta"])
        delta = float(params["delta"])
        gamma = float(params["gamma"])
        if y0.shape != (2,) or not np.all(np.isfinite(y0)) or t1 < t0:
            return False
        values = np.asarray(solution, dtype=float).ravel()
        if values.shape != (2,) or not np.all(np.isfinite(values)):
            return False
        if np.any(values <= -1e-9):
            return False

        def rhs(t, y):
            return np.array([alpha * y[0] - beta * y[0] * y[1],
                             delta * y[0] * y[1] - gamma * y[1]])

        if t1 == t0:
            expected = y0
        else:
            sol = solve_ivp(rhs, (t0, t1), y0, method="RK45", rtol=1e-10, atol=1e-10,
                            t_eval=[t1])
            if not sol.success or sol.y.shape[1] != 1:
                return False
            expected = sol.y[:, -1]
        return bool(np.all(np.abs(values - expected) <= 1e-5 * np.abs(expected) + 1e-6))
    except Exception:
        return False
