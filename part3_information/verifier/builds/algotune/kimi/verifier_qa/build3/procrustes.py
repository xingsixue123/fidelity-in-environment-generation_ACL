import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or 'solution' not in solution:
        return False
    A = np.asarray(problem['A'], dtype=float)
    B = np.asarray(problem['B'], dtype=float)
    G = np.asarray(solution['solution'], dtype=float)
    if A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1] or G.shape != A.shape:
        return False
    if not all(np.all(np.isfinite(M)) for M in (A, B, G)):
        return False
    n = A.shape[0]
    if not np.allclose(G.T @ G, np.eye(n), rtol=1e-5, atol=1e-5):
        return False
    if not np.allclose(G @ G.T, np.eye(n), rtol=1e-5, atol=1e-5):
        return False
    U, _, Vt = np.linalg.svd(B @ A.T)
    reference = U @ Vt
    return bool(np.allclose(G, reference, rtol=1e-5, atol=1e-5))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
