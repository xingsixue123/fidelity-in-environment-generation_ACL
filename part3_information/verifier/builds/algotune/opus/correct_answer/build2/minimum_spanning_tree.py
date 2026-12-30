"""Validator for the minimum_spanning_tree task.

The submitted "mst_edges" must be a list of [u, v, weight] entries such that
  * every entry is an edge of the input graph (either orientation) and its weight equals that edge's weight,
  * no edge is repeated and the edges form a forest that spans every connected component of the graph
    (i.e. a spanning tree when the graph is connected, a spanning forest otherwise - as networkx returns),
  * the total weight equals the minimum spanning tree/forest weight (any minimum tree is accepted when ties exist).
The order of the list is not checked (the text asks for (u, v) order "for consistency" but the description's own
example is not in that order).
"""
import numbers

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, minimum_spanning_tree

_WTOL = 1e-9        # absolute+relative tolerance on a single edge weight
_TOTAL_RTOL = 1e-9  # relative tolerance on the total weight


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        return None
    if isinstance(x, numbers.Integral):
        return int(x)
    if isinstance(x, numbers.Real):
        xf = float(x)
        if np.isfinite(xf) and xf == int(xf):
            return int(xf)
    return None


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    n = int(problem["num_nodes"])
    edges = problem["edges"]
    # graph: keep the minimum weight per unordered pair (the generator produces simple graphs)
    wmap = {}
    for u, v, w in edges:
        u, v, w = int(u), int(v), float(w)
        if u == v:
            continue
        key = (u, v) if u < v else (v, u)
        if key not in wmap or w < wmap[key]:
            wmap[key] = w

    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    sub = solution["mst_edges"]
    if sub is None or isinstance(sub, (str, bytes, bytearray, dict, set, frozenset)):
        return False
    sub = list(sub)

    # reference: minimum spanning forest of the graph
    if wmap:
        keys = np.array(list(wmap.keys()), dtype=np.int64)
        ws = np.array(list(wmap.values()), dtype=np.float64)
    else:
        keys = np.zeros((0, 2), dtype=np.int64)
        ws = np.zeros(0, dtype=np.float64)
    # shift weights so that zero / negative weights are not dropped as "no edge" by scipy
    shift = (1.0 - ws.min()) if ws.size and ws.min() <= 0 else 0.0
    G = coo_matrix((ws + shift, (keys[:, 0], keys[:, 1])), shape=(n, n)).tocsr()
    n_comp, comp_labels = connected_components(G, directed=False)
    T = minimum_spanning_tree(G)
    opt = float(T.sum()) - shift * T.nnz
    n_tree_edges = n - n_comp
    if len(sub) != n_tree_edges:
        return False

    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    total = 0.0
    seen = set()
    for e in sub:
        if e is None or isinstance(e, (str, bytes, bytearray, dict, set, frozenset)):
            return False
        e = list(e)
        if len(e) != 3:
            return False
        u, v = _as_int(e[0]), _as_int(e[1])
        if u is None or v is None or not (0 <= u < n and 0 <= v < n) or u == v:
            return False
        w = e[2]
        if isinstance(w, (bool, np.bool_)) or not isinstance(w, numbers.Real):
            return False
        w = float(w)
        key = (u, v) if u < v else (v, u)
        if key not in wmap or key in seen:
            return False
        if abs(w - wmap[key]) > _WTOL * (1.0 + abs(wmap[key])):
            return False
        seen.add(key)
        ru, rv = find(u), find(v)
        if ru == rv:
            return False                     # cycle
        parent[ru] = rv
        total += wmap[key]
    # n - n_comp acyclic edges of the graph necessarily span every component
    return bool(total <= opt + _TOTAL_RTOL * max(1.0, abs(opt)))
