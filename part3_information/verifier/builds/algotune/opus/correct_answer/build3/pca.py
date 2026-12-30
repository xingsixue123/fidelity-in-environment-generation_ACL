"""Validator for the pca task.

V must have shape (n_components, n_features), finite entries, orthonormal rows
(|V V^T - I| <= 1e-8 entrywise), and capture the maximal variance:
    ||Xc Q||_F^2 >= (1 - 1e-8) * sum of the top-k eigenvalues of Xc^T Xc,
where Xc is the column-centred data and Q an orthonormal basis of V's row space (so a
slightly non-normalised V cannot inflate the score).  Any orthonormal basis of the
optimal subspace (any order / signs / rotation) is accepted.
"""
import numpy as np


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["n_components"])
    if X.ndim != 2:
        return False
    m, nf = X.shape
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    a0 = np.asarray(solution)
    if a0.dtype.kind not in "iuf":
        return False
    V = np.array(a0, dtype=np.float64)
    if k == 0:
        return V.size == 0
    if V.shape != (k, nf) or not np.all(np.isfinite(V)):
        return False
    if k > nf:
        return False
    if np.max(np.abs(V @ V.T - np.eye(k))) > 1e-8:
        return False
    Xc = X - X.mean(axis=0)
    C = Xc.T @ Xc
    C = 0.5 * (C + C.T)
    ev = np.linalg.eigvalsh(C)[::-1]
    opt = float(np.sum(np.maximum(ev[:k], 0.0)))
    Q, R = np.linalg.qr(V.T)
    if np.min(np.abs(np.diag(R))) < 0.5:
        return False
    obj = float(np.sum(Q * (C @ Q)))
    total = float(np.sum(np.maximum(ev, 0.0)))
    return obj >= opt - 1e-8 * max(opt, 1e-300) - 1e-12 * total


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
