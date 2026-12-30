import numpy as np


def _truth(problem):
    from scipy.integrate import solve_ivp
    p = problem["params"]
    a, b, d, g = float(p["alpha"]), float(p["beta"]), float(p["delta"]), float(p["gamma"])

    def f(t, y):
        return [a * y[0] - b * y[0] * y[1], d * y[0] * y[1] - g * y[1]]

    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = [float(v) for v in problem["y0"]]
    sol = solve_ivp(f, (t0, t1), y0, method="DOP853", rtol=1e-13, atol=1e-13)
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
        if y.shape != (2,) or not np.all(np.isfinite(y)):
            return False
        # populations must stay positive
        if np.any(y <= 0.0):
            return False
        ref = _truth(problem)
        # accurate (1e-13) reference solution; the tolerance grows mildly with the integration length because
        # phase errors of the (periodic) solution accumulate with time even for tight-tolerance solvers
        T = abs(float(problem["t1"]) - float(problem["t0"]))
        rtol = 1e-5 * max(1.0, T / 1000.0)
        return bool(np.all(np.abs(y - ref) <= 1e-8 + rtol * np.abs(ref)))
    except Exception:
        return False
