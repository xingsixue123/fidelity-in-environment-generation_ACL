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
    A=arr(problem['matrix']); n,m=A.shape; k=problem['n_components']; U=arr(solution['U'],(n,k)); S=arr(solution['S'],(k,)); V=arr(solution['V'],(m,k))
    if np.any(S<0) or np.any(np.diff(S)>0) or not np.allclose(U.T@U,np.eye(k),rtol=0,atol=1e-5) or not np.allclose(V.T@V,np.eye(k),rtol=0,atol=1e-5):return False
    factor=2 if problem['matrix_type']=='ill_conditioned' else 1.5 if problem['matrix_type']=='sparse' else .8 if problem['matrix_type']=='low_rank' else 1
    tol=min(.9,.5*factor*(1+max(n,m)/2000)*(1+2*(1-k/min(n,m))))
    return np.linalg.norm(A-(U*S)@V.T)/max(1,np.linalg.norm(A))<=tol
