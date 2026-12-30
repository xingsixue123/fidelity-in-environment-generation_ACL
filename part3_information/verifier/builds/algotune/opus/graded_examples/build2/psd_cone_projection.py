"""Validator for psd_cone_projection.

Solution {"X": n x n finite matrix}.  With X* = sum_i max(lambda_i, 0) u_i u_i^T computed from numpy.linalg.eigh(A)
(the unique projection):
  * symmetric: numpy.allclose(X, X.T, rtol=1e-5, atol=1e-8);
  * positive semidefinite: every eigenvalue of X as given (numpy.linalg.eigvals, real part) >= -1e-5;
  * optimal: ||A - X||_F^2 within rtol 1e-5 (atol 1e-8) of ||A - X*||_F^2, and ||X - X*||_F <= 1e-5 * max(1, ||X*||_F).
"""
import numpy as np

_SYM_RTOL = 1e-5
_SYM_ATOL = 1e-8
_PSD_TOL = 1e-5
_OBJ_RTOL = 1e-5
_OBJ_ATOL = 1e-8
_DIST_RTOL = 1e-5


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    X = solution["X"]
    if X is None or isinstance(X, (str, bytes, dict, set)):
        return False
    X = np.asarray(X)
    if X.dtype == object or X.dtype.kind not in "iuf":
        return False
    X = X.astype(float)
    if X.shape != (n, n) or not np.all(np.isfinite(X)):
        return False
    if n == 0:
        return True
    if not np.allclose(X, X.T, rtol=_SYM_RTOL, atol=_SYM_ATOL):
        return False
    ev = np.linalg.eigvals(X)
    if np.min(ev.real) < -_PSD_TOL:
        return False
    As = 0.5 * (A + A.T)
    w, V = np.linalg.eigh(As)
    Xs = (V * np.maximum(w, 0.0)) @ V.T
    f = float(np.sum((A - X) ** 2))
    fs = float(np.sum((A - Xs) ** 2))
    if not np.isclose(f, fs, rtol=_OBJ_RTOL, atol=_OBJ_ATOL):
        return False
    return float(np.linalg.norm(X - Xs)) <= _DIST_RTOL * max(1.0, float(np.linalg.norm(Xs)))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
