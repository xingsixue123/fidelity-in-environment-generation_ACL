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

import networkx as nx
@guarded
def is_solution(problem,solution):
    C=arr(problem['capacity']); W=arr(problem['cost'],C.shape); n=len(C); F=arr(solution,C.shape); s=problem['s'];t=problem['t'];tol=1e-5
    if np.any(F < -tol) or np.any(F>C+tol) or np.any(np.abs(np.diag(F))>tol):return False
    if np.any((F>tol)&(F.T>tol)):return False
    net=F.sum(axis=1)-F.sum(axis=0)
    if np.any(np.abs(np.delete(net,[s,t]))>tol) or abs(net[s]+net[t])>tol:return False
    G=nx.DiGraph();G.add_nodes_from(range(n))
    for i in range(n):
        for j in range(n):
            if C[i,j]>0:G.add_edge(i,j,capacity=C[i,j],cost=W[i,j])
    ref=nx.max_flow_min_cost(G,s,t); maxflow=sum(ref.get(s,{}).values())-sum(ref.get(i,{}).get(s,0) for i in range(n)); mincost=sum(ref.get(i,{}).get(j,0)*W[i,j] for i in range(n) for j in range(n))
    return net[s]>=maxflow-tol and np.sum(F*W)<=mincost+tol
