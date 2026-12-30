import numbers

import numpy as np
from scipy.integrate import solve_ivp

_RTOL = 1e-5
_ATOL = 1e-8
_CACHE = {}


def _reference(problem):
    """Reference solution at t1 (RK45, rtol=atol=1e-10, as the benchmark's reference)."""
    params = problem["params"]
    alpha, beta = float(params["alpha"]), float(params["beta"])
    delta, gamma = float(params["delta"]), float(params["gamma"])
    y0 = np.array(problem["y0"], dtype=float)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    key = (alpha, beta, delta, gamma, tuple(y0.tolist()), t0, t1)
    if key in _CACHE:
        return _CACHE[key]

    def f(t, y):
        x, p = y
        return np.array([alpha * x - beta * x * p, delta * x * p - gamma * p])

    sol = solve_ivp(f, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
    if not sol.success:
        # fall back to a different high-accuracy integrator
        sol = solve_ivp(f, [t0, t1], y0, method="DOP853", rtol=1e-12, atol=1e-12)
        if not sol.success:
            return None
    ref = sol.y[:, -1].astype(float)
    if len(_CACHE) > 64:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[key] = ref
    return ref


def _parse_vector(solution, length):
    """A flat sequence of `length` real (non-bool) numbers -> float array, else None."""
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return None
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1 or solution.shape[0] != length or solution.dtype.kind not in "iuf":
            return None
        return solution.astype(float)
    if not isinstance(solution, (list, tuple)) or len(solution) != length:
        return None
    out = []
    for v in solution:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (numbers.Real, np.integer, np.floating)):
            return None
        out.append(float(v))
    return np.array(out, dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        sol = _parse_vector(solution, 2)
        if sol is None or not np.all(np.isfinite(sol)):
            return False
        if np.any(sol <= 0):  # populations must stay positive
            return False
        ref = _reference(problem)
        if ref is None or not np.all(np.isfinite(ref)):
            return False
        return bool(np.all(np.abs(sol - ref) <= _ATOL + _RTOL * np.abs(ref)))
    except Exception:
        return False
