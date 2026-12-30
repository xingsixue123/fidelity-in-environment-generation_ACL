import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y = np.asarray(solution, dtype=float)
        if y.shape != (3,) or not np.isfinite(y).all() or np.any(y < -1e-12):
            return False
        k1, k2, k3 = problem['k']
        def fun(t, z):
            a, b, c = z
            return [-k1*a + k3*b*c, k1*a - k2*b*b - k3*b*c, k2*b*b]
        sol = solve_ivp(fun, [problem['t0'], problem['t1']], problem['y0'], method='Radau', rtol=1e-11, atol=1e-9)
        return bool(sol.success and np.allclose(y, sol.y[:, -1], rtol=3e-5, atol=1e-11)
                    and abs(y.sum() - np.sum(problem['y0'])) <= 1e-6)
    except Exception:
        return False
