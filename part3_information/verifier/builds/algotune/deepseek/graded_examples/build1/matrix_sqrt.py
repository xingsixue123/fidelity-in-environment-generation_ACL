"""Validator for the principal matrix square-root task."""
import numpy as np


def _as_complex_array(value):
    arr = np.asarray(value)
    if arr.dtype.kind in "USO":
        flat = [complex(v) for v in arr.reshape(-1)]
        return np.asarray(flat, dtype=complex).reshape(arr.shape)
    return np.asarray(arr, dtype=complex)


def is_solution(problem, solution) -> bool:
    try:
        A = _as_complex_array(problem["matrix"])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict):
            return False
        root = solution.get("sqrtm")
        if not isinstance(root, dict):
            return False
        X = _as_complex_array(root.get("X"))
        if X.shape != (n, n):
            return False
        if not np.all(np.isfinite(X)):
            return False

        scale = max(1.0, float(np.linalg.norm(A)))
        if float(np.linalg.norm(X @ X - A)) > 1e-6 * scale:
            return False
        eig = np.linalg.eigvals(X)
        eig_scale = max(1.0, float(np.max(np.abs(eig))))
        if float(np.min(np.real(eig))) < -1e-6 * eig_scale:
            return False
        return True
    except Exception:
        return False
