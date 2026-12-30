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

from ortools.sat.python import cp_model
@guarded
def is_solution(problem,solution):
    A=arr(problem);n=len(A);path=ints(solution,n+1)
    if path[0]!=0 or path[-1]!=0 or sorted(path[:-1])!=list(range(n)) or np.any(A[path[:-1],path[1:]]<=0):return False
    cost=sum(A[path[:-1],path[1:]])
    model=cp_model.CpModel();x={(i,j):model.NewBoolVar(f'x{i}_{j}') for i in range(n) for j in range(n) if i!=j};model.AddCircuit([(i,j,v) for (i,j),v in x.items()]);model.Minimize(sum(int(A[i,j])*v for (i,j),v in x.items()));solver=cp_model.CpSolver();solver.parameters.num_search_workers=8
    status=solver.Solve(model)
    return status==cp_model.OPTIMAL and cost<=solver.ObjectiveValue()+1e-8
