"""Validator for psd_cone_projection.

The projection X* = V max(Lambda, 0) V^T of the symmetric matrix A onto the PSD cone is unique. Accepted iff
solution["X"] is a finite real n x n matrix with ||X - X*||_F <= 1e-7 * max(1, ||X*||_F); this implies X is
symmetric and PSD up to the same tolerance (Weyl), and that the objective ||A - X|| is optimal.
"""
import numpy as np

_TOL = 1e-7


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    X = solution["X"]
    if isinstance(X, (str, bytes, dict)) or X is None:
        return False
    X = np.asarray(X)
    if X.dtype == object or X.shape != (n, n):
        return False
    if X.dtype.kind == "c":
        if np.any(np.abs(X.imag) > 0):
            return False
        X = X.real
    if X.dtype.kind not in "iuf":
        return False
    X = X.astype(np.float64)
    if not np.all(np.isfinite(X)):
        return False
    if n == 0:
        return True
    w, V = np.linalg.eigh((A + A.T) / 2.0)
    Xs = (V * np.maximum(w, 0.0)) @ V.T
    return bool(np.linalg.norm(X - Xs) <= _TOL * max(1.0, float(np.linalg.norm(Xs))))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
