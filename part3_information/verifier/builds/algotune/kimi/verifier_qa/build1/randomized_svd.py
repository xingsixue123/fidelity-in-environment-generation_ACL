import numpy as np


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or not all(key in solution for key in ("U", "S", "V")):
            return False
        a = _array(problem["matrix"])
        u = _array(solution["U"])
        s = _array(solution["S"])
        v = _array(solution["V"])
        if a.ndim != 2:
            return False
        n, m = a.shape
        k = int(problem["n_components"])
        if u.shape != (n, k) or v.shape != (m, k) or s.shape != (k,):
            return False
        if not all(np.all(np.isfinite(x)) for x in (u, s, v)):
            return False
        if np.any(s < 0.0) or np.any(np.diff(s) > 0.0):
            return False
        if not np.allclose(u.T @ u, np.eye(k), rtol=0.0, atol=1e-5):
            return False
        if not np.allclose(v.T @ v, np.eye(k), rtol=0.0, atol=1e-5):
            return False
        reconstruction = (u * s) @ v.T
        error = float(np.linalg.norm(a - reconstruction, "fro")) / max(1.0, float(np.linalg.norm(a, "fro")))
        matrix_type = problem.get("matrix_type", "low_rank")
        type_factor = 2.0 if matrix_type == "ill_conditioned" else 1.5 if matrix_type == "sparse" else 0.8 if matrix_type == "low_rank" else 1.0
        tolerance = 0.5 * type_factor * (1.0 + max(n, m) / 2000.0) * (1.0 + 2.0 * (1.0 - k / min(n, m)))
        return bool(error <= min(0.9, tolerance))
    except Exception:
        return False
