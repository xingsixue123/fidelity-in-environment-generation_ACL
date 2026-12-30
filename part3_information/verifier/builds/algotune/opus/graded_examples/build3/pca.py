"""Validator for pca.

Let Xc be the column-centred data and lambda*_1 >= ... >= lambda*_r the top-r eigenvalues of Xc^T Xc. Accepted iff
the answer V is a finite r x n matrix (r = n_components) with orthonormal rows (|V V^T - I| <= 1e-6 entrywise),
the captured variance sum_i ||Xc v_i||^2 >= (1 - 1e-6) sum_i lambda*_i, and the rows are the principal components
in order: | ||Xc v_i||^2 - lambda*_i | <= 1e-6 lambda*_1 for every i (so reordered or rotated bases are rejected;
signs are free).
"""
import numpy as np

_ORTH_TOL = 1e-6
_OBJ_REL = 1e-6
_ORDER_REL = 1e-6


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    r = int(problem["n_components"])
    if X.ndim != 2:
        return False
    m, n = X.shape
    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    V = np.asarray(solution)
    if V.dtype == object or V.dtype.kind not in "iuf" or V.shape != (r, n):
        return False
    V = V.astype(np.float64)
    if not np.all(np.isfinite(V)):
        return False
    if r == 0:
        return True
    if np.max(np.abs(V @ V.T - np.eye(r))) > _ORTH_TOL:
        return False
    Xc = X - X.mean(axis=0)
    s = np.linalg.svd(Xc, compute_uv=False)
    lam_star = np.zeros(r)
    kk = min(r, s.size)
    lam_star[:kk] = s[:kk] ** 2
    lam = np.sum((Xc @ V.T) ** 2, axis=0)
    scale = max(float(lam_star[0]), 1e-300)
    if lam.sum() < (1.0 - _OBJ_REL) * lam_star.sum() - 1e-12 * scale:
        return False
    return bool(np.all(np.abs(lam - lam_star) <= _ORDER_REL * scale))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
