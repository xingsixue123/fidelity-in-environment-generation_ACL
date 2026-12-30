import numpy as np
from scipy.integrate import solve_ivp


def _check(problem, solution):
    y0 = np.asarray(problem['y0'], dtype=float)
    t0, t1 = float(problem['t0']), float(problem['t1'])
    k1, k2, k3 = (float(value) for value in problem['k'])

    def dynamics(_, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])

    radau = solve_ivp(dynamics, [t0, t1], y0, method='Radau', rtol=1e-11, atol=1e-9)
    bdf = solve_ivp(dynamics, [t0, t1], y0, method='BDF', rtol=5e-10, atol=1e-9)
    if not radau.success or not bdf.success:
        return False
    radau_state = radau.y[:, -1]
    bdf_state = bdf.y[:, -1]
    answer = np.asarray(solution, dtype=float)
    if answer.shape != y0.shape or not np.all(np.isfinite(answer)) or np.any(answer < -1e-10):
        return False
    if abs(float(np.sum(answer)) - float(np.sum(y0))) > 5e-6:
        return False
    agree = bool(np.allclose(radau_state, bdf_state, rtol=5e-6, atol=5e-9))
    rtol, atol = (3e-6, 3e-9) if agree else (1e-5, 1e-8)
    for reference in (radau_state, bdf_state):
        if not np.all(np.abs(answer - reference) <= atol + rtol * np.abs(reference)):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
