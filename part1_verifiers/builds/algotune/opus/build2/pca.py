"""Validator for the pca task.

Solution: V of shape (n_components, n_features) with orthonormal rows maximising
||(X - mean) V^T||_F^2.  The optimum is the sum of the n_components largest eigenvalues of
Xc^T Xc; any orthonormal basis of the optimal subspace (any order, any signs) is accepted.
"""
import numbers

import numpy as np

ORTHO_TOL = 1e-7     # ||V V^T - I||_F <= ORTHO_TOL * sqrt(r)
OBJ_RTOL = 1e-6      # captured variance >= opt - min(OBJ_RTOL*opt, GAP_FRAC*(lam_r - lam_{r+1})) - abs
GAP_FRAC = 0.01


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _check(problem, solution):
    X = _real_array(problem["X"])
    r = problem["n_components"]
    if X is None or X.ndim != 2:
        return False
    if isinstance(r, bool) or int(r) != r:
        return False
    r = int(r)
    m, n = X.shape
    V = _real_array(solution)
    if V is None or V.shape != (r, n) or not np.all(np.isfinite(V)):
        return False
    if r == 0:
        return True
    if r > n:
        return False

    # orthonormal rows
    G = V @ V.T
    G[np.diag_indices(r)] -= 1.0
    if not (np.linalg.norm(G) <= ORTHO_TOL * np.sqrt(r)):
        return False

    Xc = X - X.mean(axis=0, keepdims=True)
    # orthonormalise V (removes the tiny allowed non-orthogonality so it cannot inflate the objective)
    P, _, Qt = np.linalg.svd(V, full_matrices=False)
    Vo = P @ Qt
    obj = float(np.linalg.norm(Xc @ Vo.T) ** 2)

    if m <= n:
        lam = np.linalg.eigvalsh(Xc @ Xc.T)[::-1]
    else:
        lam = np.linalg.eigvalsh(Xc.T @ Xc)[::-1]
    lam = np.maximum(lam, 0.0)
    if lam.size < n:
        lam = np.concatenate([lam, np.zeros(n - lam.size)])
    opt = float(np.sum(lam[:r]))
    gap = float(lam[r - 1] - lam[r]) if r < n else np.inf
    total = float(np.sum(lam))
    tol = min(OBJ_RTOL * opt, GAP_FRAC * gap) + 1e-12 * total + 1e-300
    if not (obj >= opt - tol):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
