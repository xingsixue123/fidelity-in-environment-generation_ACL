"""Validator for eigenvectors_real.

solution = (eigenvalues, eigenvectors): eigenvalues is a length-n real vector sorted in descending
order; eigenvectors is n x n with ROW i the unit eigenvector of eigenvalue i.
Checks (s = max(1, ||A||_2)):
  * eigenvalues agree with the true spectrum (sorted descending) within 1e-8 * s each,
  * rows are orthonormal: max |V V^T - I| <= 1e-8,
  * residuals ||A v_i - lambda_i v_i|| <= 1e-8 * s for every i.
"""
import numpy as np

_TOL = 1e-8


def _numeric_array(obj):
    try:
        if obj is None or isinstance(obj, (str, bytes, dict)):
            return None
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.dtype.kind not in "iuf":
        return None
    return arr.astype(float)


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if solution is None or isinstance(solution, (str, bytes, dict, np.ndarray)):
            return False
        try:
            parts = list(solution)
        except Exception:
            return False
        if len(parts) != 2:
            return False
        lam = _numeric_array(parts[0])
        V = _numeric_array(parts[1])
        if lam is None or V is None:
            return False
        if lam.shape != (n,) or V.shape != (n, n):
            return False
        if not (np.all(np.isfinite(lam)) and np.all(np.isfinite(V))):
            return False
        if n == 0:
            return True

        true = np.linalg.eigvalsh(A)[::-1]
        s = max(1.0, float(np.max(np.abs(true))))
        tol = _TOL * s
        # sorted descending
        if np.any(np.diff(lam) > tol):
            return False
        if np.any(np.abs(np.sort(lam)[::-1] - true) > tol):
            return False
        if np.any(np.abs(lam - true) > tol):
            return False
        # orthonormal rows
        G = V @ V.T
        if np.max(np.abs(G - np.eye(n))) > _TOL:
            return False
        # residuals
        R = V @ A - lam[:, None] * V  # row i: (A v_i)^T - lambda_i v_i^T  (A symmetric)
        res = np.linalg.norm(R, axis=1)
        if np.any(res > tol):
            return False
        return True
    except Exception:
        return False
