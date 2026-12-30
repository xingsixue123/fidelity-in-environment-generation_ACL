"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np
from numbers import Number


def _array(value, shape=None, complex_ok=False, finite=True, bool_ok=False):
    if not isinstance(value, (list, tuple, np.ndarray)):
        raise ValueError("Expected an array")
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError("Masked entries")
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if a.dtype.kind == 'O':
        if any(not isinstance(x, Number) or (isinstance(x, (bool, np.bool_)) and not bool_ok) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in ('biufc' if bool_ok else 'iufc'):
        raise ValueError("Non-numeric array")
    if not complex_ok and np.iscomplexobj(a):
        if np.any(a.imag != 0):
            raise ValueError("Expected real numbers")
        a = a.real
    a = np.asarray(a, dtype=np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite entry")
    return a


def _indices(value, shape):
    a = _array(value, shape)
    if np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(np.abs(a) > 2**53):
        raise ValueError("Index out of range")
    return a.astype(np.int64)


def _scalar(value):
    if not isinstance(value, Number) or isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise ValueError("Expected real scalar")
    value = float(value)
    if not np.isfinite(value):
        raise ValueError("Nonfinite scalar")
    return value


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
            return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    n = problem['num_nodes']
    edges = solution['mst_edges']
    if not isinstance(edges,list) or any(not isinstance(e,(list,tuple)) or len(e)!=3 for e in edges):
        return False
    weights = {}
    for u,v,w in problem['edges']:
        key = (min(u,v),max(u,v))
        weights[key] = min(weights.get(key,np.inf),w)
    parent = list(range(n))
    def find(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    def union(u,v):
        u,v = find(u),find(v)
        if u==v:
            return False
        parent[u] = v
        return True
    actual = 0.0
    for edge in edges:
        u,v = _indices(edge[:2],(2,))
        if not (0<=u<n and 0<=v<n) or u==v:
            return False
        key = (min(u,v),max(u,v))
        if key not in weights:
            return False
        w = _scalar(edge[2])
        if abs(w-weights[key]) > 1e-8 + 1e-7*abs(weights[key]) or not union(u,v):
            return False
        actual += weights[key]
    # Kruskal also defines the correct spanning forest on disconnected inputs.
    parent[:] = range(n)
    optimum,count = 0.0,0
    for (u,v),w in sorted(weights.items(),key=lambda item:item[1]):
        if union(u,v):
            optimum += w
            count += 1
    return len(edges)==count and abs(actual-optimum) <= 1e-8 + 1e-8*abs(optimum)
