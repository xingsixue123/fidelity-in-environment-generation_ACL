import numpy as np


def _truth(problem):
    from scipy.integrate import solve_ivp
    k1, k2, k3 = [float(v) for v in problem["k"]]

    def f(t, y):
        return [-k1 * y[0] + k3 * y[1] * y[2],
                k1 * y[0] - k2 * y[1] ** 2 - k3 * y[1] * y[2],
                k2 * y[1] ** 2]

    def jac(t, y):
        return [[-k1, k3 * y[2], k3 * y[1]],
                [k1, -2 * k2 * y[1] - k3 * y[2], -k3 * y[1]],
                [0.0, 2 * k2 * y[1], 0.0]]

    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = [float(v) for v in problem["y0"]]
    sol = solve_ivp(f, (t0, t1), y0, method="Radau", jac=jac, rtol=1e-12, atol=[1e-15, 1e-18, 1e-15])
    if not sol.success:
        raise RuntimeError("reference integration failed")
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        y = np.asarray(solution)
        if y.dtype.kind not in "iuf":
            return False
        y = y.astype(np.float64).ravel()
        if y.shape != (3,) or not np.all(np.isfinite(y)):
            return False
        ref = _truth(problem)
        # rtol 1e-5 / atol 1e-8 on every component (y2 ~ 1e-6..1e-5 is therefore checked to ~0.1-1%,
        # y1, y3 much more tightly); the accurate reference is good to ~1e-12.
        return bool(np.all(np.abs(y - ref) <= 1e-8 + 1e-5 * np.abs(ref)))
    except Exception:
        return False
