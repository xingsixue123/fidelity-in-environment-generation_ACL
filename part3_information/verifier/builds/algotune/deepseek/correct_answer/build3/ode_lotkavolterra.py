import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
    y0 = np.asarray(problem['y0'], dtype=float)
    p = problem['params']
    a, b, dl, g = (float(p['alpha']), float(p['beta']), float(p['delta']), float(p['gamma']))
    t0, t1 = float(problem['t0']), float(problem['t1'])
    if t1 == t0:
        return y0.copy()

    def f(t, y):
        x, z = y
        return np.array([a * x - b * x * z, dl * x * z - g * z])

    sol = solve_ivp(f, (t0, t1), y0, method='DOP853', rtol=1e-12, atol=1e-13,
                    t_eval=[t1], max_step=abs(t1 - t0) / 20.0 if t1 != t0 else 1.0)
    if not sol.success:
        raise ValueError
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y = np.asarray(solution, dtype=float).ravel()
        if y.size != 2 or not np.all(np.isfinite(y)):
            return False
        if np.any(y <= 0.0):
            return False
        ref = _reference(problem)
        for a, b in zip(y, ref):
            if abs(a - b) > 1e-4 * (1.0 + abs(b)):
                return False
        return True
    except Exception:
        return False
