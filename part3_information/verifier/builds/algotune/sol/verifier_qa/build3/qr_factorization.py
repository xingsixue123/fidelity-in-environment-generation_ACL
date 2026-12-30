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

@guarded
def is_solution(problem,solution):
    A=arr(problem['matrix']); m,n=A.shape; x=solution['QR']; Q=arr(x['Q']); R=arr(x['R'])
    if Q.ndim!=2 or R.ndim!=2 or Q.shape[0]!=m or Q.shape[1]!=R.shape[0] or R.shape[1]!=n or Q.shape[1] not in (m,min(m,n)): return False
    return np.allclose(Q.T@Q,np.eye(Q.shape[1]),rtol=0,atol=1e-6) and np.max(np.abs(np.tril(R[:n,:n],-1)),initial=0)<=1e-6 and np.allclose(Q@R,A,rtol=0,atol=1e-6)
