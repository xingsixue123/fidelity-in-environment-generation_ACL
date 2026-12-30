"""Validator for the pca task.

Accepted: an (n_components x n_features) array V of finite reals such that
  * the rows are orthonormal: max |V V^T - I| <= 1e-8,
  * V maximises ||(X - mean) V^T||_F^2 up to a relative deficit of 1e-12: the objective is compared with the
    optimum sum_{i<k} sigma_i^2 of the centred data (singular values from numpy).
Any orthonormal basis of the principal subspace (any order, signs or rotation) is accepted, since the task
defines the answer through this maximisation.
"""
import numpy as np

ORTH_TOL = 1e-8
OBJ_TOL = 1e-12


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["n_components"])
    if X.ndim != 2:
        return False
    m, n = X.shape
    V = _real_array(solution)
    if V is None or V.ndim != 2 or V.shape != (k, n):
        return False
    if k > n or k < 1:
        return False
    G = V @ V.T
    G[np.diag_indices(k)] -= 1.0
    if np.max(np.abs(G)) > ORTH_TOL:
        return False
    Xc = X - X.mean(axis=0)
    s = np.linalg.svd(Xc, compute_uv=False)
    best = float(np.sum(s[:k] ** 2))
    val = float(np.sum((Xc @ V.T) ** 2))
    return val >= best * (1.0 - OBJ_TOL)
