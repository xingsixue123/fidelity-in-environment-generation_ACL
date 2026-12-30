import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem["y0"], dtype=float)
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        k = np.asarray(problem["k"], dtype=float)
        if y0.shape != (3,) or k.shape != (3,) or not np.all(np.isfinite(y0)) or not np.all(np.isfinite(k)):
            return False
        got = np.asarray(solution, dtype=float).reshape(-1)
        if got.size != 3 or not np.all(np.isfinite(got)) or np.any(got < -1e-10):
            return False
        if abs(float(np.sum(got)) - float(np.sum(y0))) > 1e-5:
            return False

        def rhs(t, y):
            y1, y2, y3 = y
            return np.array([
                -k[0] * y1 + k[2] * y2 * y3,
                k[0] * y1 - k[1] * y2 * y2 - k[2] * y2 * y3,
                k[1] * y2 * y2,
            ])

        sol = solve_ivp(rhs, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
        if not sol.success or sol.y.shape[1] == 0:
            return False
        expected = sol.y[:, -1]
        return np.allclose(got, expected, rtol=1e-5, atol=1e-10)
    except Exception:
        return False
