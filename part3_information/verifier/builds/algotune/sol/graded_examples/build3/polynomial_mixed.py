import numpy as np
from sklearn.utils.fixes import _get_threadpool_controller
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

@safe
def is_solution(problem, solution):
    roots = array(solution, (len(problem)-1,), complex_ok=True)
    with _get_threadpool_controller().limit(limits=1):
        expected = np.roots(problem)
    order = sorted(roots, key=lambda z:(z.real,z.imag), reverse=True)
    if not np.allclose(roots, order, rtol=1e-6, atol=1e-6):
        return False
    # Near-tied roots can swap in the sort on different LAPACK builds.
    roots = np.sort_complex(roots)
    expected = np.sort_complex(expected)
    return np.allclose(roots, expected, rtol=1e-6, atol=1e-6)
