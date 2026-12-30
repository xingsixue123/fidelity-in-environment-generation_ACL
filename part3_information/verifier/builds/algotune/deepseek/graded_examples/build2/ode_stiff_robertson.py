import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
    y0 = np.asarray(problem['y0'], dtype=float)
    t0, t1 = float(problem['t0']), float(problem['t1'])
    k1, k2, k3 = (float(v) for v in problem['k'])

    def f(_t, y):
        y1, y2, y3 = y
        return np.array([
            -k1 * y1 + k3 * y2 * y3,
            k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
            k2 * y2 * y2,
        ])

    sol = solve_ivp(f, [t0, t1], y0, method='Radau', rtol=1e-11, atol=1e-9, t_eval=None)
    if not sol.success:
        return None
    return np.asarray(sol.y[:, -1], dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        cand = np.asarray(solution, dtype=float).reshape(-1)
        if cand.size != 3 or not np.all(np.isfinite(cand)):
            return False
        if np.any(cand < -1e-9):
            return False
        ref = _reference(problem)
        if ref is None:
            return False
        return bool(np.allclose(cand, ref, rtol=1e-4, atol=1e-8))
    except Exception:
        return False
