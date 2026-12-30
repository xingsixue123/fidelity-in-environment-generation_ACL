"""Validator for pca.

Solution: an (n_components, n_features) array (list of lists or ndarray), finite.  With Xc the column-centred data
and lambda_1 >= lambda_2 >= ... the eigenvalues of Xc^T Xc:
  * rows orthonormal: max |V V^T - I| <= 1e-6;
  * the i-th row captures the i-th largest variance: | ||Xc v_i||^2 - lambda_i | <= 1e-5 * lambda_i + 1e-9 * lambda_1
    for every i.  This makes the rows the principal axes in the PCA order (descending explained variance, like the
    sklearn reference; the owner rejects the reference with its rows reversed) and implies the objective
    ||Xc V^T||_F^2 is maximal.  Signs are free; rotations inside (near-)degenerate eigenspaces are tolerated.
"""
import numpy as np

_ORTH_TOL = 1e-6
_VAR_RTOL = 1e-5
_VAR_ATOL = 1e-9


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=float)
    r = int(problem["n_components"])
    if X.ndim != 2:
        return False
    m, n = X.shape
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    V = np.asarray(solution)
    if V.dtype == object or V.dtype.kind not in "iuf":
        return False
    V = V.astype(float)
    if V.shape != (r, n) or not np.all(np.isfinite(V)):
        return False
    if r == 0:
        return True
    if r > n:
        return False
    if np.max(np.abs(V @ V.T - np.eye(r))) > _ORTH_TOL:
        return False
    Xc = X - X.mean(axis=0)
    sv = np.linalg.svd(Xc, compute_uv=False)
    lam = np.zeros(n)
    lam[:sv.size] = sv ** 2
    lam = np.sort(lam)[::-1][:r]
    d = np.sum((Xc @ V.T) ** 2, axis=0)
    lam1 = max(float(lam[0]), 1e-300)
    return bool(np.all(np.abs(d - lam) <= _VAR_RTOL * lam + _VAR_ATOL * lam1))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
