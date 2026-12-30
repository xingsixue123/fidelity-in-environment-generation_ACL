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
    if 'objective_value' not in solution:
        return False
    f,c,d,T = (np.asarray(problem[key],dtype=float) for key in
               ('fixed_costs','capacities','demands','transportation_costs'))
    status = _array(solution['facility_status'])
    assign = _array(solution['assignments'])
    if status.shape!=f.shape or assign.shape!=T.shape:
        return False
    opened = status.astype(bool)
    assigned = np.clip(np.rint(assign),0,1)
    if not np.all(assigned.sum(axis=0)==1) or np.any(assigned>opened[:,None]):
        return False
    if np.any(assigned@d > c*opened+1e-6):
        return False
    cost = f@opened + np.sum(T*assigned)
    y = cp.Variable(len(f),boolean=True)
    x = cp.Variable(T.shape,boolean=True)
    model = cp.Problem(cp.Minimize(f@y+cp.sum(cp.multiply(T,x))),
                       [cp.sum(x,axis=0)==1,x@d<=cp.multiply(c,y),x<=y[:,None]])
    model.solve(solver=cp.HIGHS,verbose=False)
    return (model.status in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE)
            and np.isfinite(model.value) and np.isfinite(cost)
            and cost<=1.01*model.value+1e-6)
