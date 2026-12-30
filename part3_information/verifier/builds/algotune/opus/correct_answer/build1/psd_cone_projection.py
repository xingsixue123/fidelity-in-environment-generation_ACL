"""Validator for the psd_cone_projection task.

The projection of a symmetric matrix onto the PSD cone is unique: X = V max(Lambda, 0) V^T.  The submitted X must
match it (Frobenius error relative to ||A||_F), which also implies (numerical) symmetry and positive
semidefiniteness.
"""
import numpy as np

RTOL = 1e-8


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    Xs = solution["X"]
    if Xs is None or isinstance(Xs, (str, bytes, dict, set)):
        return False
    X = np.asarray(Xs)
    if X.dtype == object or X.dtype.kind not in "iuf":
        X = np.asarray(Xs, dtype=np.float64)
    X = np.asarray(X, dtype=np.float64)
    if X.shape != (n, n) or not np.all(np.isfinite(X)):
        return False
    if n == 0:
        return True
    As = 0.5 * (A + A.T)
    w, V = np.linalg.eigh(As)
    X_ref = (V * np.maximum(w, 0.0)) @ V.T
    X_ref = 0.5 * (X_ref + X_ref.T)
    scale = max(float(np.linalg.norm(As)), 1e-300)
    err = float(np.linalg.norm(X - X_ref))
    if not np.isfinite(err) or err > RTOL * scale:
        return False
    # explicit symmetry / PSD sanity (already implied up to the tolerance above)
    if float(np.linalg.norm(X - X.T)) > 2 * RTOL * scale:
        return False
    return True
