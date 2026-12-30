import numpy as np
from scipy.integrate import solve_ivp


def _final_state(problem, method, rtol, atol):
    y0 = np.asarray(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    k1, k2, k3 = (float(v) for v in problem["k"])

    def rhs(t, state):
        y1, y2, y3 = state
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
                         k2 * y2 * y2])

    if t1 == t0:
        return y0
    sol = solve_ivp(rhs, [t0, t1], y0, method=method, rtol=rtol, atol=atol)
    if not sol.success or sol.y.shape[1] == 0:
        raise RuntimeError("reference solve failed")
    return np.asarray(sol.y[:, -1], dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        y = np.asarray(solution, dtype=float)
        if y0.shape != (3,) or y.shape != y0.shape:
            return False
        if not (np.all(np.isfinite(y0)) and np.all(np.isfinite(y))):
            return False
        if np.any(y < -1e-10):
            return False
        if abs(float(np.sum(y)) - float(np.sum(y0))) > 5e-6:
            return False

        radau = _final_state(problem, "Radau", 1e-11, 1e-9)
        bdf = _final_state(problem, "BDF", 5e-10, 1e-9)
        if not (np.all(np.isfinite(radau)) and np.all(np.isfinite(bdf))):
            return False
        agree = np.all(np.abs(radau - bdf) <= 5e-9 + 5e-6 * np.maximum(np.abs(radau), np.abs(bdf)))
        if agree:
            rtol, atol = 3e-6, 3e-9
        else:
            rtol, atol = 1e-5, 1e-8
        return bool(np.all(np.abs(y - radau) <= atol + rtol * np.abs(radau)) and
                    np.all(np.abs(y - bdf) <= atol + rtol * np.abs(bdf)))
    except Exception:
        return False
