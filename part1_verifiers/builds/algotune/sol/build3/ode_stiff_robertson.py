import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if np.asarray(solution).dtype.kind not in 'biuf':
            return False
        y = np.asarray(solution, dtype=float)
        if y.shape != (3,) or not np.isfinite(y).all() or np.any(y < -1e-10):
            return False
        k1, k2, k3 = problem['k']
        def f(t, z):
            a, b, c = z
            return [-k1*a + k3*b*c, k1*a - k2*b*b - k3*b*c, k2*b*b]
        ref = solve_ivp(f, (problem['t0'], problem['t1']), problem['y0'], method='Radau', rtol=1e-11, atol=1e-9)
        return bool(ref.success and np.allclose(y, ref.y[:, -1], rtol=1e-5, atol=1e-8))
    except Exception:
        return False
