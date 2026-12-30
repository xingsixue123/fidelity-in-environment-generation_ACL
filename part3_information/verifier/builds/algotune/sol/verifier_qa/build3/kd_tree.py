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
    P=arr(problem['points']); Q=arr(problem['queries']); nq=len(Q); k=int(problem['k']); I=np.asarray(solution['indices']); D=arr(solution['distances'],(nq,k))
    if I.shape!=(nq,k) or I.dtype.kind not in 'iu' or np.any(I<0) or np.any(I>=len(P)) or np.any(D<0) or np.any(np.diff(D,axis=1)<-1e-5):return False
    for i,q in enumerate(Q):
        if len(set(I[i]))!=k:return False
        d=np.sum((P-q)**2,axis=1)
        if not np.allclose(D[i],d[I[i]],rtol=1e-4,atol=1e-4):return False
        best=np.partition(d,k-1)[:k];best.sort()
        if not np.allclose(D[i],best,rtol=1e-4,atol=1e-4):return False
    return True
