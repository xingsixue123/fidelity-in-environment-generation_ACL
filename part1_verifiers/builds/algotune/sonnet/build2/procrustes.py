"""Validator for procrustes.

solution = {"solution": G}, G an n x n real matrix.  G must be orthogonal (max |G^T G - I| <= 1e-7) and attain the minimum of
||G A - B||_F^2 over orthogonal G, i.e. ||G A - B||_F^2 <= f* + 1e-8 (||A||_F^2 + ||B||_F^2) with f* =
||A||^2 + ||B||^2 - 2 * nuclear_norm(B A^T) (closed-form optimum, computed by SVD).
"""
import numpy as np

_ORTH = 1e-7
_REL = 1e-8


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=float)
    B = np.asarray(problem["B"], dtype=float)
    if A.ndim != 2 or A.shape != B.shape or not np.all(np.isfinite(A)) or not np.all(np.isfinite(B)):
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    G = solution["solution"]
    if isinstance(G, (str, bytes, dict)) or G is None:
        return False
    G = np.asarray(G)
    if G.dtype == object or G.dtype.kind in "USVc":
        return False
    G = G.astype(float)
    if G.shape != (n, n) or not np.all(np.isfinite(G)):
        return False
    if np.max(np.abs(G.T @ G - np.eye(n))) > _ORTH or np.max(np.abs(G @ G.T - np.eye(n))) > _ORTH:
        return False
    sv = np.linalg.svd(B @ A.T, compute_uv=False)
    scale = float(np.sum(A * A) + np.sum(B * B))
    fstar = scale - 2.0 * float(np.sum(sv))
    R = G @ A - B
    f = float(np.sum(R * R))
    return f <= fstar + _REL * scale + 1e-12


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):
            return bool(_check(problem, solution))
    except Exception:
        return False
