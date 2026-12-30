"""Validator for psd_cone_projection.

solution = {"X": n x n}.  The projection is unique: X* = sum max(lambda_i, 0) u_i u_i^T.  Accepted iff X is real, symmetric
(relative 1e-8), positive semidefinite (min eigenvalue >= -1e-8 * max(1, ||A||_2)) and ||X - X*||_F <= 1e-6 * max(1, ||X*||_F).
"""
import numpy as np


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    X = solution["X"]
    if isinstance(X, (str, bytes, dict)) or X is None:
        return False
    X = np.asarray(X)
    if X.dtype == object or X.dtype.kind in "USV":
        return False
    if X.dtype.kind == "c":
        if np.max(np.abs(X.imag), initial=0.0) > 1e-9:
            return False
        X = X.real
    X = X.astype(float)
    if X.shape != (n, n) or not np.all(np.isfinite(X)):
        return False
    As = 0.5 * (A + A.T)
    w, U = np.linalg.eigh(As)
    Xstar = (U * np.maximum(w, 0.0)) @ U.T
    scale = max(1.0, float(np.max(np.abs(w), initial=0.0)))
    if np.max(np.abs(X - X.T)) > 1e-8 * max(1.0, float(np.max(np.abs(X), initial=0.0))):
        return False
    Xs = 0.5 * (X + X.T)
    if np.min(np.linalg.eigvalsh(Xs), initial=0.0) < -1e-8 * scale:
        return False
    return float(np.linalg.norm(X - Xstar)) <= 1e-6 * max(1.0, float(np.linalg.norm(Xstar)))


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
