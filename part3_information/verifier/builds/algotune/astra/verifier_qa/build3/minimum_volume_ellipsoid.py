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

import cvxpy as cp

@_guard
def is_solution(problem, solution) -> bool:
    P = np.asarray(problem['points'],dtype=float)
    n,d = P.shape
    X,Y = (_array(solution['ellipsoid'][key]) for key in ('X','Y'))
    obj = _array(solution['objective_value'])
    if X.shape!=(d,d) or Y.shape!=(d,) or obj.shape!=():
        return False
    if not np.allclose(X,X.T,rtol=1e-5,atol=1e-8) or np.min(np.linalg.eigvalsh((X+X.T)/2)) < -1e-8:
        return False
    sign,logdet = np.linalg.slogdet(X)
    if sign<=0 or not np.isfinite(logdet) or not np.isclose(obj,-logdet,rtol=1e-5,atol=1e-8):
        return False
    if np.any(np.linalg.norm(P@X.T+Y,axis=1)>1+1e-8):
        return False
    x,y = cp.Variable((d,d),symmetric=True),cp.Variable(d)
    model = cp.Problem(cp.Minimize(-cp.log_det(x)),[cp.SOC(1,x@p+y) for p in P])
    model.solve(solver=cp.CLARABEL,verbose=False)
    return (model.status in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE) and np.isfinite(model.value)
            and abs(float(obj)-model.value)<=0.01*abs(model.value)+1e-8)
