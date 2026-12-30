import numpy as np
from sklearn.neighbors import KernelDensity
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
    X = array(problem['data_points'])
    Q = array(problem['query_points'])
    h = float(problem['bandwidth'])
    kde = KernelDensity(kernel=problem['kernel'], bandwidth=h).fit(X)
    expected = kde.score_samples(Q)
    out = np.asarray(solution['log_density'], dtype=float)
    if out.shape != expected.shape or np.any(np.isnan(out)) or np.any(np.isposinf(out)):
        return False
    if not np.array_equal(np.isneginf(out), np.isneginf(expected)):
        return False
    mask = np.isfinite(expected)
    return np.allclose(out[mask], expected[mask], rtol=1e-5, atol=1e-6)
