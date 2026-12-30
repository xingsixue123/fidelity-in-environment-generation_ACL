import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if np.asarray(solution).dtype.kind not in 'biuf':
            return False
        y = np.asarray(solution, dtype=float)
        if y.shape != (2,) or not np.isfinite(y).all() or np.any(y <= 0):
            return False
        p = problem['params']
        def f(t, z):
            x, v = z
            return [p['alpha'] * x - p['beta'] * x * v, p['delta'] * x * v - p['gamma'] * v]
        ref = solve_ivp(f, (problem['t0'], problem['t1']), problem['y0'], method='DOP853', rtol=2e-11, atol=2e-11)
        return bool(ref.success and np.allclose(y, ref.y[:, -1], rtol=2e-5, atol=2e-5))
    except Exception:
        return False
