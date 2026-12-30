import numpy as np
import scipy.sparse.linalg


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if a.ndim != 2 or k <= 0 or not np.all(np.isfinite(a)):
            return False
        n, m = a.shape
        if k > min(n, m):
            return False
        if not isinstance(solution, dict):
            return False
        u = np.asarray(solution["U"], dtype=float)
        s = np.asarray(solution["S"], dtype=float).ravel()
        v = np.asarray(solution["V"], dtype=float)
        if u.shape != (n, k) or s.shape != (k,) or v.shape != (m, k):
            return False
        if not (np.all(np.isfinite(u)) and np.all(np.isfinite(s)) and np.all(np.isfinite(v))):
            return False
        if np.any(s < -1e-9):
            return False
        if np.any(np.diff(s) > 1e-8 * max(1.0, float(np.max(np.abs(s))))):
            return False
        if np.linalg.norm(u.T @ u - np.eye(k), "fro") > 1e-5 * max(1.0, np.sqrt(k)):
            return False
        if np.linalg.norm(v.T @ v - np.eye(k), "fro") > 1e-5 * max(1.0, np.sqrt(k)):
            return False
        p = min(n, m)
        if p <= 256:
            singular = np.linalg.svd(a, compute_uv=False)
            top = singular[:k]
            tail = float(np.sqrt(np.sum(singular[k:] ** 2)))
        else:
            try:
                top = np.sort(np.abs(scipy.sparse.linalg.svds(a, k=k, return_singular_vectors=False)))[::-1]
                residual_energy = float(np.sum(a * a)) - float(np.sum(top ** 2))
                tail = float(np.sqrt(max(0.0, residual_energy)))
            except Exception:
                singular = np.linalg.svd(a, compute_uv=False)
                top = singular[:k]
                tail = float(np.sqrt(np.sum(singular[k:] ** 2)))
        singular_tol = 1e-2 * np.maximum(1.0, np.abs(top)) + 1e-6 * max(1.0, float(top[0]))
        if np.any(np.abs(s - top) > singular_tol):
            return False
        error = float(np.linalg.norm(a - (u * s) @ v.T, "fro"))
        limit = tail * (1.0 + 5e-2) + 1e-6 * max(1.0, float(np.linalg.norm(a, "fro")))
        return error <= limit
    except Exception:
        return False
