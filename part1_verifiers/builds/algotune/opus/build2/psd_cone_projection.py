"""Validator for the psd_cone_projection task.

Solution: {"X": X} where X is the (unique) projection of the symmetric matrix A onto the PSD cone,
X = sum_i max(lambda_i, 0) u_i u_i^T.  The submitted X is compared with an eigh-based projection.
"""
import numbers

import numpy as np

RTOL = 1e-7     # ||X - X*||_F <= RTOL * ||A||_F (the projection is 1-Lipschitz, so well conditioned)


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _check(problem, solution):
    A = _real_array(problem["A"])
    if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    X = _real_array(solution["X"])
    if X is None or X.shape != (n, n) or not np.all(np.isfinite(X)):
        return False
    if n == 0:
        return True
    As = 0.5 * (A + A.T)
    w, U = np.linalg.eigh(As)
    Xstar = (U * np.maximum(w, 0.0)) @ U.T
    Xstar = 0.5 * (Xstar + Xstar.T)
    tol = RTOL * float(np.linalg.norm(As))
    if not (np.linalg.norm(X - Xstar) <= tol):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
