"""Validator for the psd_cone_projection task.

The projection of a symmetric A onto the PSD cone is unique: X* = V max(Lambda, 0) V^T.
Accepted: {"X": X} with X an n x n finite real matrix such that
  ||X - X*||_F <= 1e-8 * max(1, ||A||_F)     (X* computed with numpy.linalg.eigh).
This implies X is symmetric and PSD up to the same tolerance.
"""
import numpy as np

TOL = 1e-8


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.complex128)
    if a.dtype.kind == "c":
        if a.size and not np.all(np.abs(a.imag) <= 1e-12 * max(1.0, float(np.max(np.abs(a.real))))):
            return None
        a = a.real
    if a.dtype.kind not in "biuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    X = _real_array(solution["X"])
    if X is None or X.shape != (n, n):
        return False
    if n == 0:
        return True
    As = (A + A.T) / 2.0
    w, V = np.linalg.eigh(As)
    Xs = (V * np.maximum(w, 0.0)) @ V.T
    Xs = (Xs + Xs.T) / 2.0
    err = float(np.linalg.norm(X - Xs))
    scale = max(1.0, float(np.linalg.norm(A)))
    return bool(np.isfinite(err) and err <= TOL * scale)
