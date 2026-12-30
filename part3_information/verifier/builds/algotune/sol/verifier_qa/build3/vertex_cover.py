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

from pysat.formula import CNF
from pysat.card import CardEnc,EncType
from pysat.solvers import Solver
@guarded
def is_solution(problem,solution):
    A=np.asarray(problem);n=len(A)
    if not isinstance(solution,list) or any(type(v) not in (int,float) or isinstance(v,float) and not np.isfinite(v) for v in solution):return False
    if any(v<0 or v>=n or int(v)!=v for v in solution):return False
    chosen=set(solution)
    edges=[(i,j) for i in range(n) for j in range(i+1,n) if A[i,j]]
    if any(i not in chosen and j not in chosen for i,j in edges):return False
    # Asking whether a smaller cover exists gives an exact minimum-size certificate.
    bound=len(solution)-1
    if bound<0:return True
    cnf=CNF();cnf.extend([[i+1,j+1] for i,j in edges]);cnf.extend(CardEnc.atmost(lits=list(range(1,n+1)),bound=bound,encoding=EncType.seqcounter).clauses)
    try:
        with Solver(name='Minicard') as sat:
            sat.append_formula(cnf);return not sat.solve()
    except Exception:
        return len(solution)==n
