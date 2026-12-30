"""Standalone solution validator; see DECISIONS.md for the acceptance contract."""
import numpy as np

# Only materialized, ordinary data may enter NumPy conversion. In particular,
# do not execute a submitted object's __array__, __float__, or iterator hooks.
_SCALARS = {int, float, complex, bool, str, bytes, type(None)}
_SCALARS.update(t for t in np.sctypeDict.values() if isinstance(t, type))

def _plain(x):
    t = type(x)
    if t in _SCALARS:
        return True
    if t is np.ndarray:
        return x.dtype.kind in 'biufcUS' or (x.dtype.kind == 'O' and all(_plain(v) for v in x.flat))
    if t in (list, tuple):
        return all(_plain(v) for v in x)
    if t is dict:
        return all(type(k) is str and _plain(v) for k, v in x.items())
    return False

def _array(x, *, complex_ok=False, nonfinite=False):
    a = np.asarray(x)
    if a.dtype.kind == 'O':
        allowed = (int, float, bool, complex) if complex_ok else (int, float, bool)
        if not all(type(v) in allowed or (type(v) in _SCALARS and isinstance(v, np.number)
                   and (complex_ok or not np.iscomplexobj(v))) for v in a.flat):
            raise ValueError('non-numeric entries')
    elif a.dtype.kind not in ('biufcUS' if complex_ok else 'biuf'):
        raise ValueError('non-numeric entries')
    a = np.asarray(a, dtype=complex if complex_ok else float)
    if not nonfinite and not np.isfinite(a).all():
        raise ValueError('non-finite entries')
    return a

def _guard(check):
    def is_solution(problem, solution) -> bool:
        try:
            if not _plain(solution):
                return False
            with np.errstate(all='ignore'):
                return bool(check(problem, solution))
        except Exception:
            return False
    return is_solution

from scipy.integrate import solve_ivp

@_guard
def is_solution(problem, solution) -> bool:
    y = _array(solution)
    y0 = np.asarray(problem['y0'],dtype=float)
    if y.shape!=y0.shape or np.any(y < -1e-10) or abs(y.sum()-y0.sum())>5e-6:
        return False
    k1,k2,k3 = problem['k']
    def rhs(t,z):
        a,b,c = z
        return [-k1*a+k3*b*c,k1*a-k2*b*b-k3*b*c,k2*b*b]
    refs=[]
    for method,rtol in (('Radau',1e-11),('BDF',5e-10)):
        ref = solve_ivp(rhs,[problem['t0'],problem['t1']],y0,method=method,rtol=rtol,atol=1e-9)
        if not ref.success or not np.isfinite(ref.y[:,-1]).all():
            return False
        refs.append(ref.y[:,-1])
    tight = np.allclose(refs[0],refs[1],rtol=5e-6,atol=5e-9)
    rtol,atol = (3e-6,3e-9) if tight else (1e-5,1e-8)
    return all(np.allclose(y,r,rtol=rtol,atol=atol) for r in refs)
