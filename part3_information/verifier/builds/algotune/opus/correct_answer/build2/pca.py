"""Validator for the pca task.

V (n_components x n_features) must have orthonormal rows and span the optimal subspace, i.e. maximise
||(X - mean) V^T||_F^2. Any orthonormal basis of that subspace is accepted (row order / signs / rotations).
Because the objective is only quadratically sensitive to subspace errors (an uncentred PCA or a PCA of half the
rows loses only ~1e-7..1e-10 of the objective on these instances), the check is on the subspace itself:
  * max |V V^T - I| <= 1e-8;
  * relative objective deficit <= 1e-6;
  * sin of the largest principal angle between span(V^T) and the top-k eigenspace of the centred covariance
    <= max(1e-6, 1e3 * eps / g), with g = (lambda_k - lambda_{k+1}) / lambda_1 the relative eigen-gap; when the gap
    vanishes the subspace is not unique and this test relaxes automatically (the objective test remains).
"""
import numbers

import numpy as np

_ORTHO_TOL = 1e-8
_OBJ_TOL = 1e-6
_ANGLE_TOL = 1e-6


def _as_real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["n_components"])
    if X.ndim != 2:
        return False
    m, n = X.shape
    V = _as_real_array(solution)
    if V is None or V.shape != (k, n):
        return False
    if k == 0:
        return True
    if k > n:
        return False                                   # k orthonormal rows cannot exist in R^n
    if np.max(np.abs(V @ V.T - np.eye(k))) > _ORTHO_TOL:
        return False

    Xc = X - X.mean(axis=0)
    C = Xc.T @ Xc
    C = 0.5 * (C + C.T)
    lam, U = np.linalg.eigh(C)
    lam = lam[::-1]
    U = U[:, ::-1]
    lam = np.maximum(lam, 0.0)
    fstar = float(np.sum(lam[:k]))
    Q, _ = np.linalg.qr(V.T)                           # orthonormal basis of the submitted subspace
    fsub = float(np.sum((Xc @ Q) ** 2))
    if fstar <= 0.0:
        return True                                    # all-constant data: every subspace is optimal
    if fstar - fsub > _OBJ_TOL * fstar:
        return False
    if k == n:
        return True
    gap = (lam[k - 1] - lam[k]) / lam[0]
    eps = np.finfo(float).eps
    angle_tol = _ANGLE_TOL if gap <= 0 else max(_ANGLE_TOL, 1e3 * eps / gap)
    if angle_tol >= 1.0:
        return True
    Uk = U[:, :k]
    R = Q - Uk @ (Uk.T @ Q)                            # component of span(V) outside the top-k eigenspace
    sin_max = float(np.linalg.norm(R, 2))
    return bool(sin_max <= angle_tol)
