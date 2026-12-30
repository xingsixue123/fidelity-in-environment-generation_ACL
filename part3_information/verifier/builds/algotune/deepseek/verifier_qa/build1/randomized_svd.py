import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if any(k not in solution for k in ("U", "S", "V")):
            return False
        a = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if a.ndim != 2 or a.shape[0] == 0 or a.shape[1] == 0 or k < 0:
            return False
        if k > min(a.shape) or not np.all(np.isfinite(a)):
            return False
        u = np.asarray(solution["U"], dtype=float)
        s = np.asarray(solution["S"], dtype=float)
        v = np.asarray(solution["V"], dtype=float)
        n, m = a.shape
        if u.shape != (n, k) or s.shape != (k,) or v.shape != (m, k):
            return False
        if not (np.all(np.isfinite(u)) and np.all(np.isfinite(s)) and np.all(np.isfinite(v))):
            return False
        if np.any(s < -1e-12):
            return False
        if np.any(np.diff(s) > 0.0):
            return False
        if not np.allclose(u.T @ u, np.eye(k), rtol=0.0, atol=1e-5):
            return False
        if not np.allclose(v.T @ v, np.eye(k), rtol=0.0, atol=1e-5):
            return False

        reconstruction = u @ (s[:, None] * v.T)
        relative_error = float(np.linalg.norm(a - reconstruction, ord="fro")) / max(1.0, float(np.linalg.norm(a, ord="fro")))
        base = 0.5
        matrix_type = problem.get("matrix_type", "random")
        if matrix_type == "ill_conditioned":
            base *= 2.0
        elif matrix_type == "sparse":
            base *= 1.5
        elif matrix_type == "low_rank":
            base *= 0.8
        p = min(n, m)
        tolerance = base * (1.0 + max(n, m) / 2000.0) * (1.0 + 2.0 * (1.0 - k / p))
        tolerance = min(0.9, tolerance)
        return bool(relative_error <= tolerance)
    except Exception:
        return False
