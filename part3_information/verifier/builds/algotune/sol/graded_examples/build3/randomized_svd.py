import numpy as np
from sklearn.utils.extmath import randomized_svd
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
    n,m = A.shape
    k = int(problem['n_components'])
    U = array(solution['U'], (n,k))
    S = array(solution['S'], (k,))
    V = array(solution['V'], (m,k))
    if (not close(U.T@U, np.eye(k), atol=1e-5)
        or not close(V.T@V, np.eye(k), atol=1e-5)
        or np.any(S < -1e-8) or np.any(np.diff(S) > 1e-7)):
        return False
    if not close(U.T @ A @ V, np.diag(S), rtol=1e-5, atol=1e-5):
        return False
    approx = (U*S) @ V.T
    err = np.linalg.norm(A-approx, 'fro')**2
    iters = 10 if problem['matrix_type']=='ill_conditioned' else 5
    u,s,vt = randomized_svd(A,n_components=k,n_iter=iters,random_state=42)
    baseline = np.linalg.norm(A-(u*s)@vt, 'fro')**2
    return err <= baseline + 1e-5*max(1.,np.linalg.norm(A,'fro')**2)
