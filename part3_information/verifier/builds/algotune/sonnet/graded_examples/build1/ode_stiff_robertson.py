import numbers

import numpy as np
from scipy.integrate import solve_ivp

_RTOL = 1e-5
_ATOL = 1e-8
_Y2_RTOL = 5e-2     # gross-error guard on the tiny middle species (see DECISIONS)
_CACHE = {}


def _reference(problem):
    """Reference solution at t1 (Radau, rtol=1e-11, atol=1e-9, as the benchmark's reference)."""
    y0 = np.array(problem["y0"], dtype=float)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    k1, k2, k3 = (float(x) for x in problem["k"])
    key = (k1, k2, k3, tuple(y0.tolist()), t0, t1)
    if key in _CACHE:
        return _CACHE[key]

    def f(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])

    def jac(t, y):
        y1, y2, y3 = y
        return np.array([[-k1, k3 * y3, k3 * y2],
                         [k1, -2 * k2 * y2 - k3 * y3, -k3 * y2],
                         [0.0, 2 * k2 * y2, 0.0]])

    sol = solve_ivp(f, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
    if not sol.success:
        sol = solve_ivp(f, [t0, t1], y0, method="BDF", rtol=1e-11, atol=1e-13, jac=jac)
        if not sol.success:
            return None
    ref = sol.y[:, -1].astype(float)
    if len(_CACHE) > 64:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[key] = ref
    return ref


def _parse_vector(solution, length):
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
        sol = _parse_vector(solution, 3)
        if sol is None or not np.all(np.isfinite(sol)):
            return False
        ref = _reference(problem)
        if ref is None or not np.all(np.isfinite(ref)):
            return False
        # per-component mixed tolerance |x - ref| <= atol + rtol*|ref|
        if not np.all(np.abs(sol - ref) <= _ATOL + _RTOL * np.abs(ref)):
            return False
        # mass conservation: y1 + y2 + y3 stays equal to its initial value
        y0 = np.array(problem["y0"], dtype=float)
        if abs(float(sol.sum()) - float(y0.sum())) > 1e-6 * max(1.0, abs(float(y0.sum()))):
            return False
        # y2 is far below atol for long horizons, so guard it relatively: it must not be grossly wrong
        if ref[1] > 0 and abs(sol[1] - ref[1]) > _Y2_RTOL * ref[1]:
            return False
        return True
    except Exception:
        return False
