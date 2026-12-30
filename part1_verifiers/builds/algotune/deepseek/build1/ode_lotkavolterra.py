import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem["y0"], dtype=float)
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        params = problem["params"]
        if y0.shape != (2,) or not np.all(np.isfinite(y0)):
            return False
        got = np.asarray(solution, dtype=float).reshape(-1)
        if got.size != 2 or not np.all(np.isfinite(got)) or np.any(got <= 0):
            return False

        def rhs(t, y):
            x, z = y
            return np.array([
                params["alpha"] * x - params["beta"] * x * z,
                params["delta"] * x * z - params["gamma"] * z,
            ])

        sol = solve_ivp(rhs, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
        if not sol.success or sol.y.shape[1] == 0:
            return False
        expected = sol.y[:, -1]
        return np.allclose(got, expected, rtol=1e-5, atol=1e-8)
    except Exception:
        return False
