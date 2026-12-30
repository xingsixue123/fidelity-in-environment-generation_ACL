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


import networkx as nx
from ortools.graph.python import max_flow


def _check(problem, solution):
    C = np.asarray(problem['capacity'],dtype=np.int64)
    W = np.asarray(problem['cost'],dtype=np.int64)
    n = len(C)
    F = _array(solution,(n,n))
    if np.any(F < -1e-8) or np.any(F > C+1e-8) or np.any(np.abs(F[C==0]) > 1e-8):
        return False
    s,t = problem['s'],problem['t']
    net = F.sum(axis=1)-F.sum(axis=0)
    internal = np.ones(n,dtype=bool)
    internal[[s,t]] = False
    if np.any(np.abs(net[internal]) > 1e-7) or abs(net[s]+net[t]) > 1e-7:
        return False
    u,v = np.nonzero(C)
    mf = max_flow.SimpleMaxFlow()
    mf.add_arcs_with_capacity(u,v,C[u,v])
    if mf.solve(s,t) != mf.OPTIMAL or abs(net[s]-mf.optimal_flow()) > 1e-7:
        return False
    # The supplied reference leaves NetworkX's weight='weight' default while
    # storing weights as 'cost'. Preserve its graded quality bound, and accept
    # genuinely cheaper maximum flows as well.
    graph = nx.DiGraph()
    graph.add_nodes_from(range(n))
    for a,b in zip(u,v):
        graph.add_edge(int(a),int(b),capacity=int(C[a,b]),cost=int(W[a,b]))
    reference = nx.max_flow_min_cost(graph,s,t)
    bound = sum(reference[int(a)].get(int(b),0)*int(W[a,b]) for a,b in zip(u,v))
    return np.sum(F*W) <= bound+1e-6
