import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
    y0 = np.asarray(problem['y0'], dtype=float)
    t0, t1 = float(problem['t0']), float(problem['t1'])
    p = problem['params']
    alpha, beta, delta, gamma = (float(p[k]) for k in ('alpha', 'beta', 'delta', 'gamma'))

    def f(_t, y):
        x, z = y
        return np.array([alpha * x - beta * x * z, delta * x * z - gamma * z])

    sol = solve_ivp(f, [t0, t1], y0, method='RK45', rtol=1e-10, atol=1e-10, t_eval=None)
    if not sol.success:
        return None
    return np.asarray(sol.y[:, -1], dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        cand = np.asarray(solution, dtype=float).reshape(-1)
        if cand.size != 2 or not np.all(np.isfinite(cand)):
            return False
        if np.any(cand < -1e-8):
            return False
        ref = _reference(problem)
        if ref is None:
            return False
        return bool(np.allclose(cand, ref, rtol=1e-4, atol=1e-8))
    except Exception:
        return False
