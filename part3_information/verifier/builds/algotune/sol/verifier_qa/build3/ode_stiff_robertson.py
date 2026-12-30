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

from scipy.integrate import solve_ivp
@guarded
def is_solution(problem,solution):
    y0=arr(problem['y0']); y=arr(solution,y0.shape); k1,k2,k3=problem['k']
    if np.any(y < -1e-10) or abs(np.sum(y)-np.sum(y0))>5e-6:return False
    def f(t,z):
        a,b,c=z;return [-k1*a+k3*b*c,k1*a-k2*b*b-k3*b*c,k2*b*b]
    a=solve_ivp(f,(problem['t0'],problem['t1']),y0,method='Radau',rtol=1e-11,atol=1e-9)
    b=solve_ivp(f,(problem['t0'],problem['t1']),y0,method='BDF',rtol=5e-10,atol=1e-9)
    if not a.success or not b.success:return False
    r1=a.y[:,-1];r2=b.y[:,-1]; agree=np.all(np.abs(r1-r2)<=5e-9+5e-6*np.abs(r1));rtol,atol=(3e-6,3e-9) if agree else (1e-5,1e-8)
    return all(np.all(np.abs(y-r)<=atol+rtol*np.abs(r)) for r in (r1,r2))
