"""Validator for psd_cone_projection.

solution = {"X": X}, X a finite n x n array/list. Accept iff
  * X is symmetric: |X - X^T| <= 1e-8 + 1e-5 * |X^T| element-wise,
  * X is PSD: every eigenvalue of X (np.linalg.eigvals, real part) is >= -1e-5 (the absolute
    threshold that reproduces the owner's verdicts on noisy reference outputs),
  * X is the projection: ||X - X*||_F <= 1e-5 * max(1, ||X*||_F), X* = sum_i max(lambda_i, 0) u_i u_i^T
    from eigh of A (the projection is unique; this also implies the objective is optimal).
"""
import numpy as np

_SYM_RTOL = 1e-5
_SYM_ATOL = 1e-8
_PSD_TOL = 1e-5
_X_RTOL = 1e-5


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        Xs = solution["X"]
        if Xs is None or isinstance(Xs, (str, bytes, dict)):
            return False
        try:
            X = np.asarray(Xs)
        except Exception:
            return False
        if X.dtype.kind not in "iuf" or X.shape != (n, n):
            return False
        X = X.astype(float)
        if not np.all(np.isfinite(X)):
            return False
        if n == 0:
            return True
        if np.any(np.abs(X - X.T) > _SYM_ATOL + _SYM_RTOL * np.abs(X.T)):
            return False
        ev = np.linalg.eigvals(X)
        if np.any(np.real(ev) < -_PSD_TOL):
            return False
        w, V = np.linalg.eigh(0.5 * (A + A.T))
        Xopt = (V * np.maximum(w, 0.0)) @ V.T
        nopt = float(np.linalg.norm(Xopt))
        return bool(float(np.linalg.norm(X - Xopt)) <= _X_RTOL * max(1.0, nopt))
    except Exception:
        return False
