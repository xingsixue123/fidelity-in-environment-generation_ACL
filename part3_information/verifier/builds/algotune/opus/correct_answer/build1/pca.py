"""Validator for the pca task.

V (n_components x n_features) must have orthonormal rows and maximise ||(X - mean) V^T||_F^2.  The optimum is the
sum of the top-k eigenvalues of the scatter matrix C = Xc^T Xc.  Any orthonormal basis of the optimal subspace (any
signs / rotations within it) is accepted; the captured variance may fall short of the optimum by at most
min(1e-9 * opt, 1e-4 * (lambda_k - lambda_{k+1})) (but never less than 1e-12 * opt).
"""
import numpy as np

ORTH_TOL = 1e-8


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = problem["n_components"]
    if X.ndim != 2 or isinstance(k, bool):
        return False
    k = int(k)
    m, d = X.shape
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    V = np.asarray(solution)
    if V.dtype == object or V.dtype.kind not in "iuf":
        V = np.asarray(solution, dtype=np.float64)
    V = np.asarray(V, dtype=np.float64)
    if V.shape != (k, d) or not np.all(np.isfinite(V)):
        return False
    if k == 0:
        return True
    if np.max(np.abs(V @ V.T - np.eye(k))) > ORTH_TOL:
        return False
    Xc = X - X.mean(axis=0)
    C = Xc.T @ Xc
    lam = np.linalg.eigvalsh(0.5 * (C + C.T))[::-1]
    lam = np.maximum(lam, 0.0)
    kk = min(k, d)
    opt = float(np.sum(lam[:kk]))
    val = float(np.linalg.norm(Xc @ V.T) ** 2)
    if opt <= 0.0:
        return True  # constant data: every orthonormal V is optimal
    gap = float(lam[kk - 1] - lam[kk]) if kk < d else float(lam[kk - 1])
    tol = max(min(1e-9 * opt, 1e-4 * gap), 1e-12 * opt)
    return val >= opt - tol
