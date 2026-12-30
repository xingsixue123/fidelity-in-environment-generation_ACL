import numpy as np
from scipy.integrate import solve_ivp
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
    out = array(solution, (3,))
    if np.any(out < -1e-9):
        return False
    k1,k2,k3 = problem['k']
    def rhs(t,y):
        a,b,c=y
        return [-k1*a+k3*b*c, k1*a-k2*b*b-k3*b*c, k2*b*b]
    ref = solve_ivp(rhs, [problem['t0'],problem['t1']], problem['y0'],
                    method='Radau', rtol=1e-11, atol=1e-9)
    return ref.success and np.allclose(out, ref.y[:,-1], rtol=3e-5, atol=1e-8)
