"""Validator for the psd_cone_projection task.

The projection of a symmetric A onto the PSD cone is unique: X* = V max(Lambda, 0) V^T. The submitted X must
be symmetric, positive semidefinite and equal to X* up to floating-point tolerance.
"""
import numbers

import numpy as np

_TOL = 1e-8   # ||X - X*||_F, ||X - X^T||_F and the PSD violation, all relative to ||A||_F


def _as_real_array(x):
    """Finite float64 ndarray built from purely numeric (non-string) data, else None."""
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    X = _as_real_array(solution["X"])
    if X is None or X.shape != (n, n):
        return False
    if n == 0:
        return True
    As = 0.5 * (A + A.T)
    scale = np.linalg.norm(As)
    if scale == 0.0:
        return bool(np.all(X == 0.0))
    tol = _TOL * scale

    # symmetric
    if np.linalg.norm(X - X.T) > tol:
        return False
    # equal to the unique projection
    w, V = np.linalg.eigh(As)
    Xstar = (V * np.maximum(w, 0.0)) @ V.T
    if np.linalg.norm(X - Xstar) > tol:
        return False
    # positive semidefinite (up to tolerance)
    if np.linalg.eigvalsh(0.5 * (X + X.T))[0] < -tol:
        return False
    return True
