import numpy as np

_RTOL = 1e-5     # per component, numpy.allclose style
_ATOL = 1e-8
_Y2_REL = 1e-2   # the tiny, slaved intermediate y2 must additionally be right in relative terms


def _true_final_state(problem):
    from scipy.integrate import solve_ivp
    y0 = np.asarray(problem["y0"], dtype=np.float64).reshape(-1)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    k1, k2, k3 = [float(v) for v in problem["k"]]

    def f(t, y):
        return [-k1 * y[0] + k3 * y[1] * y[2],
                k1 * y[0] - k2 * y[1] ** 2 - k3 * y[1] * y[2],
                k2 * y[1] ** 2]

    def jac(t, y):
        return [[-k1, k3 * y[2], k3 * y[1]],
                [k1, -2 * k2 * y[1] - k3 * y[2], -k3 * y[1]],
                [0.0, 2 * k2 * y[1], 0.0]]

    if t1 == t0:
        return y0
    for method, rt, at in (("Radau", 1e-10, 1e-18), ("Radau", 1e-12, 1e-22), ("BDF", 1e-10, 1e-18), ("LSODA", 1e-10, 1e-18)):
        try:
            sol = solve_ivp(f, [t0, t1], y0, method=method, rtol=rt, atol=at, jac=jac)
            if sol.success and np.all(np.isfinite(sol.y[:, -1])):
                return sol.y[:, -1]
        except Exception:
            continue
    return None


def is_solution(problem, solution) -> bool:
    try:
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        arr = np.asarray(solution)
        if arr.dtype.kind not in "iuf" or arr.shape != (3,):
            return False
        s = arr.astype(np.float64)
        if not np.all(np.isfinite(s)):
            return False
        ref = _true_final_state(problem)
        if ref is None:
            return False
        if not np.all(np.abs(s - ref) <= _ATOL + _RTOL * np.abs(ref)):
            return False
        # concentrations are non-negative and the total is conserved
        if np.any(s < -_ATOL):
            return False
        if abs(float(np.sum(s)) - float(np.sum(np.asarray(problem["y0"], dtype=np.float64)))) > 1e-6:
            return False
        if abs(s[1] - ref[1]) > _Y2_REL * abs(ref[1]):
            return False
        return True
    except Exception:
        return False
