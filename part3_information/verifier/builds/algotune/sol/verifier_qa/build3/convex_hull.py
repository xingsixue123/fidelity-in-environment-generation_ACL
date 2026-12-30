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
    P=arr(problem['points']); v=solution['hull_vertices']; h=solution['hull_points']
    if not isinstance(v,(list,np.ndarray)) or not isinstance(h,(list,np.ndarray)):return False
    idx=ints(v,len(v),floating=True); n=len(P); m=len(idx)
    if m<3 or len(set(idx))!=m or np.min(idx)<0 or np.max(idx)>=n:return False
    H=arr(h,(m,2))
    if not np.allclose(H,P[idx],rtol=1e-5,atol=1e-6):return False
    if len(np.unique(H,axis=0))!=m or np.sum(H[:,0]*np.roll(H[:,1],-1)-H[:,1]*np.roll(H[:,0],-1))<=0:return False
    E=np.roll(H,-1,axis=0)-H; turns=E[:,0]*np.roll(E,-1,axis=0)[:,1]-E[:,1]*np.roll(E,-1,axis=0)[:,0]
    if np.any(turns<0):return False
    cross=E[:,0,None]*(P[None,:,1]-H[:,None,1])-E[:,1,None]*(P[None,:,0]-H[:,None,0])
    return np.all(cross>=-1e-9)
