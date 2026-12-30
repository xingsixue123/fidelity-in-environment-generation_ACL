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
    X = array(problem['X'])
    m,n = X.shape
    k = int(problem['n_components'])
    V = array(solution, (k,n))
    if not close(V @ V.T, np.eye(k), rtol=1e-6, atol=1e-6):
        return False
    X = X-X.mean(axis=0)
    C = X.T @ X
    top = np.linalg.eigvalsh(C)[-k:][::-1]
    row_variances = np.einsum('ij,jk,ik->i',V,C,V)
    return np.all(np.abs(row_variances-top) <= 2e-5*max(1.,top[0]))
