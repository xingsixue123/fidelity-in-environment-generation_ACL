import numpy as np
from _validator_common import is_matrix


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        if not is_matrix(solution.get("solution"), A.shape[0], A.shape[1]):
            return False
        G = np.asarray(solution["solution"], dtype=float)
        if not np.all(np.isfinite(G)) or np.max(np.abs(G @ G.T - np.eye(A.shape[0]))) > 1e-5:
            return False
        U, _, Vt = np.linalg.svd(B @ A.T)
        reference = U @ Vt
        return bool(np.max(np.abs(G - reference)) <= 1e-5 + 1e-5 * np.max(np.abs(reference)))
    except Exception:
        return False
