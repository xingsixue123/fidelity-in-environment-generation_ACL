import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "solution" not in solution:
            return False
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        raw = solution["solution"]
        if not isinstance(raw, (list, tuple)) and type(raw) is not np.ndarray:
            return False
        array = np.asarray(raw)
        if array.shape != A.shape or array.dtype.kind not in "biuf" or A.shape != B.shape or A.ndim != 2:
            return False
        G = np.asarray(array, dtype=float)
        if not np.all(np.isfinite(G)):
            return False
        U, _, Vt = np.linalg.svd(B @ A.T)
        reference = U @ Vt
        if not np.allclose(G, reference, rtol=1e-5, atol=1e-5):
            return False
        return bool(np.allclose(G.T @ G, np.eye(A.shape[0]), rtol=0.0, atol=1e-5) and np.allclose(G @ G.T, np.eye(A.shape[0]), rtol=0.0, atol=1e-5))
    except Exception:
        return False
