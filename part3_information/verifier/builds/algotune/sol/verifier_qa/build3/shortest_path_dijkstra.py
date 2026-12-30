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

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path
@guarded
def is_solution(problem,solution):
    try:
        G=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape']);ref=shortest_path(G,method='D',directed=False)
    except Exception:return solution.get('distance_matrix')==[]
    got=solution['distance_matrix'];n=len(ref)
    if not isinstance(got,(list,np.ndarray)) or len(got)!=n:return False
    for i,row in enumerate(got):
        if len(row)!=n:return False
        for j,v in enumerate(row):
            if np.isinf(ref[i,j]):
                if v is not None and not (isinstance(v,(int,float,np.number)) and np.isposinf(v)):return False
            elif not isinstance(v,(int,float,np.number)) or v is None or not np.isfinite(float(v)) or abs(float(v)-ref[i,j])>1e-8+1e-5*abs(ref[i,j]):return False
    return True
