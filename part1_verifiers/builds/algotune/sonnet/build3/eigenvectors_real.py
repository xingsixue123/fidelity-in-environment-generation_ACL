"""Validator for eigenvectors_real.

solution must be a (list/tuple) pair (eigenvalues, eigenvectors) of real finite numbers with
  * eigenvalues: n values in descending order that match the true spectrum (eigvalsh) to 1e-8 * max(1, ||A||);
  * eigenvectors: n x n matrix. The task text says "array of n eigenvectors" (row i = eigenvector i, which is what the
    reference returns) but its example is written column-wise; BOTH layouts are accepted. For the chosen layout the
    vectors must be orthonormal (max |V^T V - I| <= 1e-8) and satisfy ||A v_i - lambda_i v_i||_2 <= 1e-8 * max(1,||A||)
    for the eigenvalue lambda_i at the same position.
Sign / basis freedom inside degenerate eigenspaces is accepted.
"""
import numpy as np

_TOL = 1e-8


def _real_array(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError
        a = a.real
    if a.dtype == object or a.dtype.kind not in "fiu":
        raise ValueError
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        raise ValueError
    return a


def is_solution(problem, solution):
    try:
        A = _real_array(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0:
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        vals = _real_array(solution[0])
        vecs = _real_array(solution[1])
        if vals.shape != (n,) or vecs.shape != (n, n):
            return False
        As = (A + A.T) / 2.0
        ref = np.linalg.eigvalsh(As)[::-1]
        scale = max(1.0, float(np.max(np.abs(ref))))
        if np.max(np.abs(vals - ref)) > _TOL * scale:
            return False
        if np.any(np.diff(vals) > _TOL * scale * 1e-3):
            return False
        for M in (vecs.T, vecs):  # columns of M are the eigenvectors: rows-layout first, then columns-layout
            if np.max(np.abs(M.T @ M - np.eye(n))) > _TOL:
                continue
            R = A @ M - M * vals[None, :]
            if np.max(np.linalg.norm(R, axis=0)) <= _TOL * scale:
                return True
        return False
    except Exception:
        return False
