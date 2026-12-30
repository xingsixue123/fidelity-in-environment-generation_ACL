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
    P=arr(problem['points']);d=P.shape[1];e=solution['ellipsoid'];X=arr(e['X'],(d,d));Y=arr(e['Y'],(d,));obj=float(solution['objective_value'])
    if not np.isfinite(obj) or not np.allclose(X,X.T,rtol=1e-5,atol=1e-8) or np.min(np.linalg.eigvalsh((X+X.T)/2))<-1e-8 or np.any(np.linalg.norm(P@X.T+Y,axis=1)>1+1e-8):return False
    sign,ld=np.linalg.slogdet(X)
    if sign<=0 or not np.isclose(obj,-ld,rtol=1e-5,atol=1e-8):return False
    xx=cp.Variable((d,d),symmetric=True);yy=cp.Variable(d);cons=[cp.norm(xx@p+yy,2)<=1 for p in P];ref=cp.Problem(cp.Minimize(-cp.log_det(xx)),cons)
    try:ref.solve(solver=cp.CLARABEL,verbose=False)
    except Exception:return False
    return ref.status=='optimal' and np.isfinite(ref.value) and abs(obj-ref.value)<=.01*abs(ref.value)+1e-8
