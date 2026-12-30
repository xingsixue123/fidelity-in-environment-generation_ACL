"""Validator for qr_factorization.

solution = {"QR": {"Q": Q, "R": R}} with A = Q R, Q having orthonormal columns, R upper triangular.
Any valid factorisation is accepted (sign choices, algorithm, list / numpy formats).
"""
import numpy as np

_ORTH_TOL = 1e-8      # max |Q^T Q - I|
_RECON_TOL = 1e-9     # ||QR - A||_F <= tol * ||A||_F  (plus tiny absolute slack)
_TRI_TOL = 1e-10      # |R_ij| for i > j, relative to max(1, max|R|)


def _mat(x):
    """Convert to a finite real float64 2-D array, or None."""
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":
        return None
    a = a.astype(np.float64)
    if a.ndim != 2 or a.size == 0 or not np.all(np.isfinite(a)):
        return None
    return a


def _is_solution_impl(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = _mat(problem["matrix"])
        if A is None:
            return False
        qr = solution.get("QR")
        if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
            return False
        Q = _mat(qr["Q"])
        R = _mat(qr["R"])
        if Q is None or R is None:
            return False
        m, n = A.shape
        k = Q.shape[1]
        # reduced (k = min(m, n)) or full (k = m) factorisation
        if Q.shape[0] != m or R.shape != (k, n) or k not in (min(m, n), m):
            return False
        if k > m:
            return False
        # orthonormal columns
        G = Q.T @ Q
        if np.max(np.abs(G - np.eye(k))) > _ORTH_TOL:
            return False
        # upper triangular
        low = np.tril(R, -1)
        if low.size and np.max(np.abs(low)) > _TRI_TOL * max(1.0, np.max(np.abs(R))):
            return False
        # reconstruction
        err = np.linalg.norm(Q @ R - A)
        if err > _RECON_TOL * np.linalg.norm(A) + 1e-12:
            return False
        return True
    except Exception:
        return False


# --- BLAS oversubscription on busy many-core machines can make dense linear algebra orders of magnitude slower;
# run the check on a single BLAS thread when threadpoolctl (a scikit-learn dependency) is available.
try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None


def _single_thread():
    import contextlib
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        with _single_thread():
            return bool(_is_solution_impl(problem, solution))
    except Exception:
        return False
