import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem['y0'], dtype=float)
        t0 = float(problem['t0'])
        t1 = float(problem['t1'])
        params = problem['params']
        alpha = float(params['alpha'])
        beta = float(params['beta'])
        delta = float(params['delta'])
        gamma = float(params['gamma'])

        try:
            y = np.asarray(solution, dtype=float)
        except Exception:
            return False
        if y.shape != y0.shape:
            return False
        if not np.all(np.isfinite(y)):
            return False
        if np.any(y < -1e-12):
            return False

        def lotka_volterra(t, state):
            x, pred = state
            return np.array([
                alpha * x - beta * x * pred,
                delta * x * pred - gamma * pred,
            ])

        try:
            sol = solve_ivp(
                lotka_volterra,
                [t0, t1],
                y0,
                method='RK45',
                rtol=1e-10,
                atol=1e-10,
                dense_output=False,
            )
        except Exception:
            return False
        if not sol.success:
            return False
        ref = sol.y[:, -1]
        if not np.all(np.isfinite(ref)):
            return False

        return bool(np.all(np.abs(y - ref) <= 1e-8 + 1e-5 * np.abs(ref)))
    except Exception:
        return False
