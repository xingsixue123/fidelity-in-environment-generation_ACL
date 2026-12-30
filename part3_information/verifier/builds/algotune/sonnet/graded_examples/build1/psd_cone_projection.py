import numpy as np


def _numeric_array(x):
    a = np.asarray(x)
    if a.dtype.kind not in "fiuc":  # reject bool / object / str
        return None
    return a


def _check(problem, solution) -> bool:
    """X must be the (unique) Euclidean projection of the symmetric matrix A onto the PSD cone,
    i.e. sum_i max(lambda_i, 0) u_i u_i^T.  Checked as ||X - X*||_F <= 1e-6 ||X*||_F (+ tiny absolute floor)."""
    try:
        A = _numeric_array(problem["A"])
        if A is None or A.dtype.kind == "c":
            return False
        A = A.astype(np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        if not isinstance(solution, dict) or "X" not in solution:
            return False
        X = _numeric_array(solution["X"])
        if X is None or X.shape != (n, n):
            return False
        if X.dtype.kind == "c":
            # tolerate a negligible imaginary part (e.g. np.linalg.eig output), nothing more
            if not (np.all(np.isfinite(X.real)) and np.all(np.isfinite(X.imag))):
                return False
            if np.max(np.abs(X.imag), initial=0.0) > 1e-9 * max(1.0, float(np.max(np.abs(X.real), initial=0.0))):
                return False
            X = X.real
        X = X.astype(np.float64)
        if not np.all(np.isfinite(X)):
            return False

        As = (A + A.T) / 2.0  # the task guarantees symmetry; symmetrise against round-off only
        w, U = np.linalg.eigh(As)
        Xs = (U * np.maximum(w, 0.0)) @ U.T
        nX = float(np.linalg.norm(Xs))
        nA = float(np.linalg.norm(A))
        tol = 1e-6 * nX + 1e-9 * nA
        if float(np.linalg.norm(X - Xs)) > tol:
            return False
        return True
    except Exception:
        return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
