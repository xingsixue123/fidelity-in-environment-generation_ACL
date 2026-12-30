import contextlib
import numpy as np

try:  # BLAS oversubscription can make dense eigen-solves 100x slower; harmless if unavailable
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None


def _single_thread():
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()

_RES_TOL = 1e-9     # relative Frobenius residual ||X X - A|| / ||A||
_EIG_TOL = 1e-9     # allowed negative real part of an eigenvalue of X (relative to the spectral radius)


def _to_complex_matrix(x, n):
    """Accept numeric arrays (real/complex), nested lists of Python/NumPy complex numbers and complex strings like '1+2j'."""
    a = np.asarray(x)
    if a.dtype.kind in "iufc":
        c = a.astype(np.complex128)
    elif a.dtype.kind in "OUS":
        flat = []
        for v in a.reshape(-1).tolist():
            if isinstance(v, (bool, np.bool_)):
                return None
            if isinstance(v, bytes):
                v = v.decode()
            if isinstance(v, str):
                v = complex(v.replace(" ", ""))
            elif isinstance(v, (int, float, complex, np.number)):
                v = complex(v)
            else:
                return None
            flat.append(v)
        c = np.array(flat, dtype=np.complex128).reshape(a.shape)
    else:
        return None
    if c.shape != (n, n) or not np.all(np.isfinite(c)):
        return None
    return c


def is_solution(problem, solution) -> bool:
    try:
        A = _to_complex_matrix(problem["matrix"], np.asarray(problem["matrix"]).shape[0])
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        inner = solution["sqrtm"]
        if not isinstance(inner, dict) or "X" not in inner:
            return False
        X = _to_complex_matrix(inner["X"], n)
        if X is None:
            return False
        nA = np.linalg.norm(A)
        res = np.linalg.norm(X @ X - A)
        if not np.isfinite(res) or res > _RES_TOL * max(nA, 1e-300) + 1e-12:
            return False
        # principal root: every eigenvalue of X has a non-negative real part
        with _single_thread():
            ev = np.linalg.eigvals(X)
        rho = float(np.max(np.abs(ev))) if ev.size else 0.0
        if np.any(ev.real < -_EIG_TOL * max(rho, 1.0)):
            return False
        return True
    except Exception:
        return False
