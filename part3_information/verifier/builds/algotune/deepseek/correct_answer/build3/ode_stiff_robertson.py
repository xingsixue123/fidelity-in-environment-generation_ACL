import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
    y0 = np.asarray(problem['y0'], dtype=float)
    k = [float(v) for v in problem['k']]
    t0, t1 = float(problem['t0']), float(problem['t1'])
    if t1 == t0:
        return y0.copy()
    k1, k2, k3 = k

    def f(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
                         k2 * y2 * y2])

    sol = solve_ivp(f, (t0, t1), y0, method='Radau', rtol=1e-12, atol=1e-13,
                    t_eval=[t1])
    if not sol.success:
        raise ValueError
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y = np.asarray(solution, dtype=float).ravel()
        if y.size != 3 or not np.all(np.isfinite(y)):
            return False
        if np.any(y < -1e-12):
            return False
        y0 = np.asarray(problem['y0'], dtype=float)
        mass0 = float(y0.sum())
        if abs(float(y.sum()) - mass0) > 1e-7 * (1.0 + abs(mass0)):
            return False
        ref = _reference(problem)
        for a, b in zip(y, ref):
            tol = 1e-5 * abs(b) + 1e-8
            if abs(a - b) > tol:
                return False
        return True
    except Exception:
        return False
