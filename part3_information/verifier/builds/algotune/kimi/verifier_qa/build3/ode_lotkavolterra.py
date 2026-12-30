import numpy as np
from scipy.integrate import solve_ivp


def _check(problem, solution):
    y0 = np.asarray(problem['y0'], dtype=float)
    t0, t1 = float(problem['t0']), float(problem['t1'])
    params = problem['params']
    alpha, beta = float(params['alpha']), float(params['beta'])
    delta, gamma = float(params['delta']), float(params['gamma'])

    def dynamics(_, y):
        prey, predator = y
        return np.array([alpha * prey - beta * prey * predator, delta * prey * predator - gamma * predator])

    reference_solution = solve_ivp(dynamics, [t0, t1], y0, method='RK45', rtol=1e-10, atol=1e-10)
    if not reference_solution.success:
        return False
    reference = reference_solution.y[:, -1]
    answer = np.asarray(solution, dtype=float)
    if answer.shape != y0.shape or not np.all(np.isfinite(answer)) or np.any(answer < 0):
        return False
    return bool(np.all(np.abs(answer - reference) <= 1e-8 + 1e-5 * np.abs(reference)))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
