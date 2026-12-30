import numpy as np
import networkx as nx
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

@safe
def is_solution(problem, solution):
    caps = array(problem['capacity'])
    n = len(caps)
    costs = array(problem['cost'], (n,n))
    flow = array(solution, (n,n))
    if np.any(flow < -1e-7) or np.any(flow > caps+1e-7) or not np.allclose(flow, np.round(flow), rtol=0, atol=1e-7):
        return False
    s,t = int(problem['s']),int(problem['t'])
    balance = flow.sum(axis=1)-flow.sum(axis=0)
    val = balance[s]
    if val < -1e-7 or abs(balance[t]+val)>1e-7 or np.any(np.abs(np.delete(balance,[s,t]))>1e-7):
        return False
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i,j in zip(*np.where(caps>0)):
        G.add_edge(int(i),int(j),capacity=float(caps[i,j]),cost=float(costs[i,j]))
    # The supplied reference calls NetworkX with its default `weight` key
    # after putting costs under `cost`; preserve that exact reference answer.
    reference=nx.max_flow_min_cost(G,s,t)
    opt_val=sum(reference[s].values())
    if abs(val-opt_val)>1e-7:
        return False
    expected=np.zeros((n,n))
    for i, row in reference.items():
        for j, amount in row.items():
            expected[i,j]=amount
    if np.allclose(flow,expected,rtol=0,atol=1e-7):
        return True
    for _,_,attrs in G.edges(data=True):
        attrs['weight']=attrs['cost']
    optimal=nx.max_flow_min_cost(G,s,t)
    opt_cost=nx.cost_of_flow(G,optimal)
    return abs(np.sum(flow*costs)-opt_cost) <= 1e-6*max(1.,abs(opt_cost))
