"""Validator for the max_flow_min_cost task (numpy + networkx reference).

The answer is an n x n real matrix of flows.  With tolerance 1e-5 (absolute) it must be: non-negative, within the edge
capacities (so no flow on non-edges, no flow in both directions, no self-loops), conserve flow at every node other
than s and t, have net outflow of s equal to net inflow of t, carry at least the reference maximum flow value, and
cost at most the reference minimum cost (networkx max_flow_min_cost).  Flows need not be integral.
If the reference cannot be computed the answer is rejected.
"""
import warnings

import numpy as np

_TOL = 1e-5


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _reference(cap, cost, s, t):
    import networkx as nx
    n = cap.shape[0]
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    ii, jj = np.nonzero(cap > 0)
    for i, j in zip(ii.tolist(), jj.tolist()):
        c = cap[i, j]
        w = cost[i, j]
        G.add_edge(i, j, capacity=int(c) if float(c).is_integer() else float(c),
                   cost=int(w) if float(w).is_integer() else float(w))
    flow = nx.max_flow_min_cost(G, s, t)
    F = np.zeros((n, n))
    for i, row in flow.items():
        for j, v in row.items():
            F[i, j] = v
    value = F[s, :].sum() - F[:, s].sum()
    return float(value), float(np.sum(cost * F))


def _check(problem, solution):
    cap = np.array(problem['capacity'], dtype=np.float64)
    cost = np.array(problem['cost'], dtype=np.float64)
    s = int(problem['s'])
    t = int(problem['t'])
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    if not (0 <= s < n and 0 <= t < n) or s == t:
        return False
    F = _real(solution)
    if F is None or F.shape != (n, n):
        return False
    if np.any(F < -_TOL):
        return False
    if np.any(F > cap + _TOL):
        return False
    if np.any(np.abs(np.diag(F)) > _TOL):
        return False
    if np.any((F > _TOL) & (F.T > _TOL)):
        return False
    inflow = F.sum(axis=0)
    outflow = F.sum(axis=1)
    net = outflow - inflow  # net outflow per node
    mask = np.ones(n, dtype=bool)
    mask[[s, t]] = False
    if np.any(np.abs(net[mask]) > _TOL):
        return False
    value = net[s]
    if abs(value + net[t]) > _TOL or value < -_TOL:
        return False
    try:
        ref_value, ref_cost = _reference(cap, cost, s, t)
    except Exception:
        return False
    if not (np.isfinite(ref_value) and np.isfinite(ref_cost)):
        return False
    if value < ref_value - _TOL:
        return False
    if float(np.sum(cost * F)) > ref_cost + _TOL:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
