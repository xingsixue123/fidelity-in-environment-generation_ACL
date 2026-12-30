import numpy as np
from scipy.integrate import solve_ivp


def _integrate(y0, t0, t1, k, method, rtol, atol):
    k1, k2, k3 = k

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([
            -k1 * y1 + k3 * y2 * y3,
            k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
            k2 * y2 ** 2,
        ])

    try:
        sol = solve_ivp(
            rober, [t0, t1], y0, method=method, rtol=rtol, atol=atol, dense_output=False
        )
    except Exception:
        return None
    if not sol.success:
        return None
    ref = sol.y[:, -1]
    if not np.all(np.isfinite(ref)):
        return None
    return np.asarray(ref, dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem['y0'], dtype=float)
        t0 = float(problem['t0'])
        t1 = float(problem['t1'])
        k = tuple(float(v) for v in problem['k'])
        if y0.shape != (3,):
            return False

        try:
            y = np.asarray(solution, dtype=float)
        except Exception:
            return False
        if y.shape != y0.shape or not np.all(np.isfinite(y)):
            return False

        radau = _integrate(y0, t0, t1, k, 'Radau', 1e-11, 1e-9)
        if radau is None:
            return False
        bdf = _integrate(y0, t0, t1, k, 'BDF', 5e-10, 1e-9)
        if bdf is None:
            return False

        agree = np.all(np.abs(radau - bdf) <= 5e-9 + 5e-6 * np.abs(radau))
        if agree:
            rtol, atol = 3e-6, 3e-9
        else:
            rtol, atol = 1e-5, 1e-8

        for ref in (radau, bdf):
            if np.any(np.abs(y - ref) > atol + rtol * np.abs(ref)):
                return False

        if np.any(y < -1e-10):
            return False
        if abs(float(np.sum(y)) - float(np.sum(y0))) > 5e-6:
            return False
        return True
    except Exception:
        return False
