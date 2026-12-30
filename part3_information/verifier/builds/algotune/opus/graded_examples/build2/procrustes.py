"""Validator for procrustes.

Solution {"solution": n x n finite matrix G}.  Checks: G orthogonal, max |G^T G - I| <= 1e-6; and G optimal: either
max |G - G*| <= 1e-6 where G* = U V^T from the SVD of M = B A^T (the unique optimum when M is nonsingular), or -
covering a (near-)singular M with several optima - tr(G^T M) >= tr(G*^T M) - 1e-9 * max(1, sum of singular values),
i.e. the objective ||GA - B||_F^2 is optimal to rounding level.
"""
import numpy as np

_ORTH_TOL = 1e-6
_G_TOL = 1e-6
_OBJ_RTOL = 1e-9


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=float)
    B = np.asarray(problem["B"], dtype=float)
    if A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    G = solution["solution"]
    if G is None or isinstance(G, (str, bytes, dict, set)):
        return False
    G = np.asarray(G)
    if G.dtype == object or G.dtype.kind not in "iuf":
        return False
    G = G.astype(float)
    if G.shape != (n, n) or not np.all(np.isfinite(G)):
        return False
    if n == 0:
        return True
    if np.max(np.abs(G.T @ G - np.eye(n))) > _ORTH_TOL:
        return False
    M = B @ A.T
    U, S, Vt = np.linalg.svd(M)
    Gs = U @ Vt
    if np.max(np.abs(G - Gs)) <= _G_TOL:
        return True
    best = float(np.sum(S))
    val = float(np.sum(G * M))
    return val >= best - _OBJ_RTOL * max(1.0, best)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
