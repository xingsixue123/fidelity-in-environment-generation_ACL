import numpy as np
import contextlib

try:
    from threadpoolctl import threadpool_limits as _threadpool_limits
except Exception:  # threadpoolctl is optional
    _threadpool_limits = None


def _single_thread():
    """Run dense linear algebra single-threaded (multi-threaded LAPACK can be pathologically slow for small sizes)."""
    if _threadpool_limits is None:
        return contextlib.nullcontext()
    try:
        return _threadpool_limits(limits=1)
    except Exception:
        return contextlib.nullcontext()



def _to_complex_matrix(x, n):
    a = np.asarray(x)
    if a.dtype.kind in "US":
        a = np.array([[complex(str(s).replace(" ", "")) for s in row] for row in a.tolist()], dtype=np.complex128)
    elif a.dtype.kind == "O":
        a = np.array([[complex(s if not isinstance(s, str) else s.replace(" ", "")) for s in row]
                      for row in a.tolist()], dtype=np.complex128)
    elif a.dtype.kind in "fiuc":
        a = a.astype(np.complex128)
    else:
        raise ValueError("unsupported dtype")
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        raise ValueError("bad matrix")
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = _to_complex_matrix(problem["matrix"], np.asarray(problem["matrix"]).shape[0])
        n = A.shape[0]
        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        s = solution["sqrtm"]
        if not isinstance(s, dict) or "X" not in s:
            return False
        X = _to_complex_matrix(s["X"], n)

        # X @ X = A  (relative Frobenius residual)
        R = X @ X - A
        nA = float(np.linalg.norm(A))
        if float(np.linalg.norm(R)) > 1e-7 * max(nA, 1e-300):
            return False

        # principal root: no eigenvalue of X in the open left half plane
        with _single_thread():
            ev = np.linalg.eigvals(X)
        if np.min(ev.real) < -1e-8 * max(1.0, float(np.max(np.abs(ev)))):
            return False
        return True
    except Exception:
        return False
