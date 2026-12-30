import numpy as np
import functools
from numbers import Number

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

def array(x, shape=None, complex_ok=False):
    raw = np.asarray(x)
    if raw.dtype.kind == 'O' and all(isinstance(v, Number) for v in raw.flat):
        pass
    elif raw.dtype.kind not in 'biufc' and not (complex_ok and raw.dtype.kind in 'US'):
        raise ValueError("not numeric")
    a = np.asarray(x, dtype=complex if complex_ok else float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if not np.all(np.isfinite(a)):
        raise ValueError("nonfinite")
    return a

def integers(x, shape=None):
    a = np.asarray(x)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if a.dtype.kind not in 'iu':
        raise ValueError("not integers")
    return a.astype(np.int64)

def _kruskal(n, edges):
    parent = list(range(n)); size = [1]*n
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    total = 0.; count = 0
    for u,v,w in sorted(edges,key=lambda e:e[2]):
        a,b = find(int(u)),find(int(v))
        if a != b:
            parent[a] = b
            size[b] += size[a]
            total += w
            count += 1
    return total,count

@safe
def is_solution(problem, solution):
    n = int(problem['num_nodes'])
    original = array(problem['edges'])
    raw = solution['mst_edges']
    if not isinstance(raw, list) or any(not isinstance(edge, list) for edge in raw):
        return False
    out = array(raw)
    if out.shape != (n-1,3):
        return False
    edges = {}
    for u,v,w in original:
        if int(u)!=u or int(v)!=v:
            return False
        edges.setdefault((min(int(u),int(v)),max(int(u),int(v))),[]).append(w)
    for u,v,w in out:
        if int(u)!=u or int(v)!=v or int(u)==int(v):
            return False
        key = (min(int(u),int(v)),max(int(u),int(v)))
        if key not in edges or not any(abs(w-z)<=1e-8*max(1.,abs(z)) for z in edges[key]):
            return False
    got,cnt = _kruskal(n,out)
    optimum,connected = _kruskal(n,original)
    return cnt==n-1 and connected==n-1 and abs(got-optimum)<=1e-7*max(1.,abs(optimum))
