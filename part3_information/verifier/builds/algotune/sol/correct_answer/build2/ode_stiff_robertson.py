import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        ans = np.asarray(solution, dtype=float)
        if ans.shape != (3,) or not np.isfinite(ans).all() or np.any(ans < -1e-10):
            return False
        k1, k2, k3 = problem['k']
        def f(t, z):
            a, b, c = z
            return [-k1 * a + k3 * b * c,
                    k1 * a - k2 * b * b - k3 * b * c,
                    k2 * b * b]
        sol = solve_ivp(f, (problem['t0'], problem['t1']), problem['y0'],
                        method='Radau', rtol=1e-11, atol=1e-9)
        return bool(sol.success and np.allclose(ans, sol.y[:, -1], rtol=1e-5, atol=1e-9))
    except BaseException:
        return False
