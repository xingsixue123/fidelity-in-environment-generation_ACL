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
    A = array(problem['matrix'], complex_ok=True)
    X = array(solution['sqrtm']['X'], A.shape, complex_ok=True)
    if not close(X @ X, A, rtol=2e-6, atol=2e-6):
        return False
    # For the generated nonsingular matrices, the principal branch has
    # eigenvalues in the open right half-plane.
    w = np.linalg.eigvals(X)
    return np.all(w.real >= -1e-7*max(1., np.linalg.norm(X)))
