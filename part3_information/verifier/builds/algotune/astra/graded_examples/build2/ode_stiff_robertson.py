"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np
from numbers import Number


def _array(value, shape=None, complex_ok=False, finite=True, bool_ok=False):
    if not isinstance(value, (list, tuple, np.ndarray)):
        raise ValueError("Expected an array")
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError("Masked entries")
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if a.dtype.kind == 'O':
        if any(not isinstance(x, Number) or (isinstance(x, (bool, np.bool_)) and not bool_ok) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in ('biufc' if bool_ok else 'iufc'):
        raise ValueError("Non-numeric array")
    if not complex_ok and np.iscomplexobj(a):
        if np.any(a.imag != 0):
            raise ValueError("Expected real numbers")
        a = a.real
    a = np.asarray(a, dtype=np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite entry")
    return a


def _indices(value, shape):
    a = _array(value, shape)
    if np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(np.abs(a) > 2**53):
        raise ValueError("Index out of range")
    return a.astype(np.int64)


def _scalar(value):
    if not isinstance(value, Number) or isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise ValueError("Expected real scalar")
    value = float(value)
    if not np.isfinite(value):
        raise ValueError("Nonfinite scalar")
    return value


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
            return bool(_check(problem, solution))
    except Exception:
        return False


from scipy.integrate import solve_ivp


def _check(problem, solution):
    got = _array(solution,(3,))
    if np.any(got < -1e-9) or abs(got.sum()-sum(problem['y0']))>1e-6:
        return False
    k1,k2,k3 = problem['k']
    def fun(t,y):
        a,b,c = y
        u = -k1*a+k3*b*c
        v = k2*b*b
        return [u,-u-v,v]
    def jac(t,y):
        a,b,c = y
        return [[-k1,k3*c,k3*b],[k1,-2*k2*b-k3*c,-k3*b],[0,2*k2*b,0]]
    ref = solve_ivp(fun,(problem['t0'],problem['t1']),problem['y0'],method='Radau',jac=jac,rtol=1e-11,atol=1e-9)
    return ref.success and np.allclose(got,ref.y[:,-1],rtol=1e-5,atol=1e-8)
