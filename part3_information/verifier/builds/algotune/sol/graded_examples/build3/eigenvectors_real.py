import numpy as np
import functools
from numbers import Number

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

def array(x, shape=None, complex_ok=False):
    raw = np.asarray(x)
    if raw.dtype.kind == 'O' and all(isinstance(v, Number) for v in raw.flat):
        pass
    elif raw.dtype.kind not in 'biufc' and not (complex_ok and raw.dtype.kind in 'US'):
        raise ValueError("not numeric")
    a = np.asarray(x, dtype=complex if complex_ok else float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if not np.all(np.isfinite(a)):
        raise ValueError("nonfinite")
    return a

def close(a, b, rtol=1e-6, atol=1e-8):
    return np.allclose(a, b, rtol=rtol, atol=atol)

@safe
def is_solution(problem, solution):
    A = array(problem)
    n = A.shape[0]
    if len(solution) != 2:
        return False
    w = array(solution[0], (n,))
    V = array(solution[1], (n, n))  # eigenvectors are rows
    scale = max(1., np.linalg.norm(A, ord=2))
    return (np.all(np.diff(w) <= 1e-8*scale)
            and close(V @ V.T, np.eye(n), 1e-6, 1e-6)
            and np.linalg.norm(V @ A - w[:, None]*V, ord='fro') <= 2e-6*scale*np.sqrt(n))
