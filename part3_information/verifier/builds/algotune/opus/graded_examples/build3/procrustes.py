"""Validator for procrustes (orthogonal Procrustes, G = U V^T from svd(B A^T)).

Accepted iff solution["solution"] is a finite n x n matrix G with |G^T G - I| <= 1e-8 entrywise and
||G - G*||_F <= 1e-6 ||G*||_F, where G* = U V^T is the optimum. If B A^T is (numerically) singular the optimum is
not unique; then the objective test ||GA - B||_F^2 <= opt + 1e-9 * (||A||^2 + ||B||^2) is used instead.
"""
import numpy as np

_ORTH_TOL = 1e-8
_SOL_TOL = 1e-6
_OBJ_TOL = 1e-9


def _check(problem, solution):
    A = problem.get("A")
    B = problem.get("B")
    A = np.asarray(A, dtype=np.float64)
    B = np.asarray(B, dtype=np.float64)
    if A.ndim != 2 or A.shape != B.shape:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    G = solution["solution"]
    if isinstance(G, (str, bytes, dict)) or G is None:
        return False
    G = np.asarray(G)
    if G.dtype == object or G.dtype.kind not in "iuf" or G.shape != (n, n):
        return False
    G = G.astype(np.float64)
    if not np.all(np.isfinite(G)):
        return False
    if np.max(np.abs(G.T @ G - np.eye(n)), initial=0.0) > _ORTH_TOL:
        return False
    if n == 0:
        return True

    M = B @ A.T
    U, s, Vt = np.linalg.svd(M)
    Gs = U @ Vt
    if s[-1] > 1e-8 * max(s[0], 1e-300):
        return bool(np.linalg.norm(G - Gs) <= _SOL_TOL * np.linalg.norm(Gs))
    # non-unique optimum: compare objective values
    opt = np.linalg.norm(Gs @ A - B) ** 2
    val = np.linalg.norm(G @ A - B) ** 2
    return bool(val <= opt + _OBJ_TOL * (np.linalg.norm(A) ** 2 + np.linalg.norm(B) ** 2))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
