import numpy as np
from functools import wraps

def plain(x):
    if type(x) is np.ndarray:
        return x.dtype.kind != 'O'
    if type(x) in (list, tuple):
        return all(plain(y) for y in x)
    if type(x) is dict:
        return all(type(k) in (str,int) and plain(v) for k,v in x.items())
    return type(x) in (int,float,complex,bool,str,bytes,type(None)) or isinstance(x,bytes) or type(x).__module__ == 'numpy' and isinstance(x,np.generic)

def guarded(f):
    @wraps(f)
    def g(problem, solution):
        try:
            return bool(plain(solution) and f(problem,solution))
        except Exception:
            return False
    return g

def arr(x, shape=None, complex_ok=False, finite=True):
    if not complex_ok and np.asarray(x).dtype.kind in 'USO': raise ValueError('nonnumeric')
    a=np.asarray(x,dtype=complex if complex_ok else float)
    if shape is not None and a.shape != shape: raise ValueError('shape')
    if finite and not np.all(np.isfinite(a)): raise ValueError('nonfinite')
    return a

def ints(x, n, floating=False):
    a=np.asarray(x)
    if a.shape!=(n,) or a.dtype.kind not in ('i','u','f'): raise ValueError('indices')
    if a.dtype.kind=='f' and (not floating or not np.all(np.isfinite(a)) or not np.all(a==np.floor(a))): raise ValueError('nonintegral')
    return a.astype(int)

import cvxpy as cp
@guarded
def is_solution(problem,solution):
    f=arr(problem['fixed_costs']);s=arr(problem['capacities']);d=arr(problem['demands']);c=arr(problem['transportation_costs'],(len(f),len(d))); nf,nc=c.shape
    solution['objective_value']; y=np.asarray(solution['facility_status'],dtype=bool)
    if y.shape!=(nf,):return False
    raw=arr(solution['assignments'],(nf,nc));x=np.rint(raw)
    if np.any(x<0) or np.any(x>1) or np.any(x.sum(0)!=1) or np.any(x>y[:,None]) or np.any(x@d>s*y+1e-6):return False
    obj=f@y+np.sum(c*x)
    yy=cp.Variable(nf,boolean=True);xx=cp.Variable((nf,nc),boolean=True)
    constraints=[cp.sum(xx,axis=0)==1,xx@d<=cp.multiply(s,yy),xx<=yy[:,None]]
    prob=cp.Problem(cp.Minimize(f@yy+cp.sum(cp.multiply(c,xx))),constraints)
    try:prob.solve(solver=cp.HIGHS,verbose=False)
    except Exception:return False
    return prob.status=='optimal' and np.isfinite(prob.value) and obj<=1.01*prob.value+1e-6
