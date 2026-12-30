import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=float).ravel()
        k = np.asarray(problem["k"], dtype=float).ravel()
        if y0.shape != (3,) or k.shape != (3,):
            return False
        if not (np.all(np.isfinite(y0)) and np.all(np.isfinite(k))) or t1 < t0:
            return False
        values = np.asarray(solution, dtype=float).ravel()
        if values.shape != (3,) or not np.all(np.isfinite(values)):
            return False
        if np.any(values < -1e-10):
            return False

        def rhs(t, y):
            y1, y2, y3 = y
            return np.array([-k[0] * y1 + k[2] * y2 * y3,
                             k[0] * y1 - k[1] * y2 * y2 - k[2] * y2 * y3,
                             k[1] * y2 * y2])

        if t1 == t0:
            expected = y0
        else:
            sol = solve_ivp(rhs, (t0, t1), y0, method="Radau", rtol=1e-11, atol=1e-9,
                            t_eval=[t1])
            if not sol.success or sol.y.shape[1] != 1:
                return False
            expected = sol.y[:, -1]
        return bool(np.all(np.abs(values - expected) <= 1e-5 * np.abs(expected) + 1e-9))
    except Exception:
        return False
