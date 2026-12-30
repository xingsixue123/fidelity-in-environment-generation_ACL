"""Validator for pca.

solution: array V of shape (n_components, d).  Rows orthonormal (max |V V^T - I| <= 1e-6) and the captured variance
||(X - mean) V^T||_F^2 must reach the optimum (sum of the n_components largest squared singular values of the centred
data) up to a relative deficit of 1e-5.  Any orthonormal basis of the optimal subspace (any signs / rotation of the rows /
order of the rows) is accepted since the objective does not depend on it.
"""
import numpy as np

_ORTH = 1e-6
_REL = 1e-5


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=float)
    k = int(problem["n_components"])
    if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
        return False
    m, d = X.shape
    if isinstance(solution, (dict, str, bytes)) or solution is None:
        return False
    V = np.asarray(solution)
    if V.dtype == object or V.dtype.kind in "USVc":
        return False
    V = V.astype(float)
    if V.shape != (k, d) or not np.all(np.isfinite(V)):
        return False
    if np.max(np.abs(V @ V.T - np.eye(k))) > _ORTH:
        return False
    Xc = X - X.mean(axis=0)
    # optimum: top-k eigenvalues of the Gram matrix of the smaller side
    G = Xc.T @ Xc if d <= m else Xc @ Xc.T
    ev = np.linalg.eigvalsh(G)
    kk = min(k, ev.size)
    opt = float(np.sum(np.clip(ev[::-1][:kk], 0.0, None)))
    got = float(np.sum((Xc @ V.T) ** 2))
    return got >= opt * (1.0 - _REL) - 1e-12 * max(1.0, opt)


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
