import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        ans = np.asarray(solution, dtype=float)
        if ans.shape != (2,) or not np.isfinite(ans).all() or np.any(ans <= 0):
            return False
        p = problem['params']
        def f(t, z):
            x, y = z
            return [p['alpha'] * x - p['beta'] * x * y,
                    p['delta'] * x * y - p['gamma'] * y]
        sol = solve_ivp(f, (problem['t0'], problem['t1']), problem['y0'],
                        method='RK45', rtol=1e-10, atol=1e-10)
        return bool(sol.success and np.allclose(ans, sol.y[:, -1], rtol=1e-5, atol=1e-6))
    except BaseException:
        return False
