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
    A = array(problem['matrix'])
    n = A.shape[0]
    d = solution['LU']
    P, L, U = (array(d[k], (n,n)) for k in ('P','L','U'))
    return (close(P @ P.T, np.eye(n), atol=1e-7)
            and close(P.sum(axis=0), np.ones(n), atol=1e-7)
            and close(P.sum(axis=1), np.ones(n), atol=1e-7)
            and close(P, np.round(P), atol=1e-7)
            and close(L, np.tril(L), atol=1e-7)
            and close(np.diag(L), np.ones(n), atol=1e-7)
            and close(U, np.triu(U), atol=1e-7)
            and close(P @ L @ U, A, rtol=1e-6, atol=1e-6))
