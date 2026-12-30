import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def _truth(problem):
    from scipy.integrate import solve_ivp
    k1, k2, k3 = [float(v) for v in problem["k"]]

    def f(t, y):
        y1, y2, y3 = y
        return [-k1 * y1 + k3 * y2 * y3,
                k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                k2 * y2 ** 2]

    def jac(t, y):
        y1, y2, y3 = y
        return [[-k1, k3 * y3, k3 * y2],
                [k1, -2.0 * k2 * y2 - k3 * y3, -k3 * y2],
                [0.0, 2.0 * k2 * y2, 0.0]]

    y0 = np.asarray(problem["y0"], dtype=float)
    sol = solve_ivp(f, [float(problem["t0"]), float(problem["t1"])], y0, method="Radau", jac=jac,
                    rtol=1e-10, atol=1e-11)
    if not sol.success:
        raise RuntimeError("reference integration failed")
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        a = np.asarray(solution)
        if a.dtype.kind not in "fiu" or a.shape != (3,):
            return False
        y = a.astype(float)
        if not np.all(np.isfinite(y)):
            return False
        ref = _truth(problem)
        return bool(np.all(np.abs(y - ref) <= _ATOL + _RTOL * np.abs(ref)))
    except Exception:
        return False
