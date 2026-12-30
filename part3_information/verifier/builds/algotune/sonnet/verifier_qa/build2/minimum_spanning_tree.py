"""Validator for the minimum_spanning_tree task (networkx reference).

The edge list must equal the reference exactly: same edges (including the reference's choice among equal-weight
ties: networkx Kruskal), each given as [u, v, weight] with u < v, sorted by (u, v), identical weights.  u and v are
compared by value (integral floats are fine).
"""
import warnings

import numpy as np


def _reference(problem):
    import networkx as nx
    G = nx.Graph()
    G.add_nodes_from(range(problem['num_nodes']))
    for (u, v, w) in problem['edges']:
        G.add_edge(u, v, weight=w)
    out = []
    for (u, v, data) in nx.minimum_spanning_edges(G, data=True):
        if u > v:
            u, v = v, u
        out.append([u, v, data['weight']])
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def _intval(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        f = float(v)
        if np.isfinite(f) and f == int(f):
            return int(f)
    return None


def _check(problem, solution):
    if not isinstance(solution, dict):
        return False
    edges = dict.get(solution, 'mst_edges')
    if not (isinstance(edges, (list, tuple)) or type(edges) is np.ndarray):
        return False
    ref = _reference(problem)
    if len(edges) != len(ref):
        return False
    for e, r in zip(edges, ref):
        if not (isinstance(e, (list, tuple)) or type(e) is np.ndarray) or len(e) != 3:
            return False
        u = _intval(e[0])
        v = _intval(e[1])
        w = e[2]
        if u is None or v is None:
            return False
        if isinstance(w, (bool, np.bool_)) or not isinstance(w, (int, float, np.integer, np.floating)):
            return False
        if not (u < v):
            return False
        if u != r[0] or v != r[1]:
            return False
        if not (float(w) == float(r[2])):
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
