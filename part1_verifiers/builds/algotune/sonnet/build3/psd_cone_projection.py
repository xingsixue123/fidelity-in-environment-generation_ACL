"""Validator for psd_cone_projection.

solution = {'X': n x n real matrix}. The projection of symmetric A onto the PSD cone is unique:
X* = sum max(lambda_i, 0) u_i u_i^T. Accepted iff X is finite n x n, symmetric (|X - X^T|_max <= 1e-8*scale),
positive semidefinite (implied: lambda_min(X_sym) >= -||X - X*||_F >= -1e-8*scale) and ||X - X*||_F <= 1e-8*scale,
with scale = max(1, ||A||_F).
"""
import numpy as np


def is_solution(problem, solution):
    try:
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
        if X.dtype.kind == "c":
            if np.any(X.imag != 0):
                return False
            X = X.real
        if X.dtype == object or X.dtype.kind not in "fiu":
            return False
        X = X.astype(float)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        As = (A + A.T) / 2.0
        scale = max(1.0, float(np.linalg.norm(As)))
        if np.max(np.abs(X - X.T)) > 1e-8 * scale:
            return False
        w, V = np.linalg.eigh(As)
        Xstar = (V * np.maximum(w, 0.0)) @ V.T
        # X* is PSD, so ||X - X*|| <= 1e-8*scale also implies lambda_min(X_sym) >= -1e-8*scale
        return bool(np.linalg.norm(X - Xstar) <= 1e-8 * scale)
    except Exception:
        return False
