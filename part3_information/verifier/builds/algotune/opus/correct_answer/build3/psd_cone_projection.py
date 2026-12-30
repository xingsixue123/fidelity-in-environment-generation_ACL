"""Validator for the psd_cone_projection task.

The projection of a symmetric A onto the PSD cone is unique:
X* = V max(Lambda, 0) V^T.  The submitted X must be symmetric, PSD (up to rounding) and
equal X* up to a small relative tolerance (measured against ||A||_F).  A complex array
with negligible imaginary part (as np.linalg.eig, used by the task's reference, can
return) is accepted as real.
"""
import numpy as np


def _real_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind == "c":
        # e.g. from np.linalg.eig (as in the task's reference): accept only if the
        # imaginary part is negligible
        if not np.all(np.isfinite(a0)):
            return None
        re = np.real(a0)
        if np.max(np.abs(np.imag(a0)), initial=0.0) > 1e-10 * max(np.max(np.abs(re), initial=0.0), 1e-300):
            return None
        a0 = re
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "X" not in solution:
        return False
    X = _real_matrix(solution["X"], (n, n))
    if X is None:
        return False
    if n == 0:
        return True
    As = 0.5 * (A + A.T)
    w, V = np.linalg.eigh(As)
    Xref = (V * np.maximum(w, 0.0)) @ V.T
    Xref = 0.5 * (Xref + Xref.T)
    scale = max(np.linalg.norm(As), 1e-300)
    specA = max(np.max(np.abs(w)), 1e-300)
    # symmetric
    if np.linalg.norm(X - X.T) > 1e-10 * scale:
        return False
    # close to the unique projection
    if np.linalg.norm(X - Xref) > 1e-7 * scale:
        return False
    # positive semidefinite up to rounding
    lam_min = np.linalg.eigvalsh(0.5 * (X + X.T))[0]
    if lam_min < -1e-7 * specA:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
