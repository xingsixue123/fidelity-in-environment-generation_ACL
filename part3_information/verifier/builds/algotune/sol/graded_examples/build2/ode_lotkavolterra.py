import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y = np.asarray(solution, dtype=float)
        if y.shape != (2,) or not np.isfinite(y).all() or np.any(y <= 0):
            return False
        p = problem['params']
        def fun(t, z):
            x, v = z
            return [p['alpha'] * x - p['beta'] * x * v,
                    p['delta'] * x * v - p['gamma'] * v]
        sol = solve_ivp(fun, [problem['t0'], problem['t1']], problem['y0'], rtol=1e-10, atol=1e-10)
        return bool(sol.success and np.allclose(y, sol.y[:, -1], rtol=1e-5, atol=1e-7))
    except Exception:
        return False
