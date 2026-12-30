"""Validator for the minimum_spanning_tree task.

mst_edges must be a list of [u, v, weight] triples such that
  * every triple is an edge of the input graph (either orientation) with its weight,
  * no edge is repeated and the edges form a forest that spans every connected
    component (exactly num_nodes - #components edges, no cycle),
  * the total weight equals the minimum spanning tree/forest weight.
Any minimum spanning tree is accepted when several exist (ties).  The order of the
edges is not checked: the text asks for (u, v) order but the description's own example
is ordered by weight, so both (and any other order) are accepted; either orientation
[u, v] / [v, u] of an edge is accepted.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def _find(par, a):
    root = a
    while par[root] != root:
        root = par[root]
    while par[a] != root:
        par[a], a = root, par[a]
    return root


def _num(x):
    if isinstance(x, (bool, np.bool_)):
        raise ValueError
    if isinstance(x, (int, np.integer)):
        return float(x)
    if isinstance(x, (float, np.floating)):
        return float(x)
    raise ValueError


def _idx(x):
    if isinstance(x, (bool, np.bool_)):
        raise ValueError
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and float(x).is_integer():
        return int(x)
    raise ValueError


def _mst_weight(n, edges_uvw):
    # Kruskal on the input edges (minimum spanning forest weight).
    order = sorted(range(len(edges_uvw)), key=lambda i: edges_uvw[i][2])
    par = list(range(n))
    total = 0.0
    for i in order:
        u, v, w = edges_uvw[i]
        a, b = _find(par, u), _find(par, v)
        if a != b:
            par[a] = b
            total += w
    return total


def _check(problem, solution):
    n = int(problem["num_nodes"])
    raw_edges = problem["edges"]
    edges = []
    wmap = {}
    for e in raw_edges:
        u, v, w = int(e[0]), int(e[1]), float(e[2])
        edges.append((u, v, w))
        key = (u, v) if u <= v else (v, u)
        wmap.setdefault(key, []).append(w)

    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    sol = solution["mst_edges"]
    if isinstance(sol, np.ndarray):
        if sol.ndim != 2 or (sol.size and sol.shape[1] != 3):
            return False
        sol = sol.tolist()
    if not isinstance(sol, (list, tuple)):
        return False

    # number of connected components of the input graph
    if edges:
        rows = np.array([e[0] for e in edges] + [e[1] for e in edges])
        cols = np.array([e[1] for e in edges] + [e[0] for e in edges])
        g = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
        ncomp = connected_components(g, directed=False)[0]
    else:
        ncomp = n
    if len(sol) != n - ncomp:
        return False

    par = list(range(n))
    total = 0.0
    for item in sol:
        if isinstance(item, np.ndarray):
            item = item.tolist()
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            return False
        u, v = _idx(item[0]), _idx(item[1])
        w = _num(item[2])
        if not (0 <= u < n and 0 <= v < n) or u == v:
            return False
        if not np.isfinite(w):
            return False
        key = (u, v) if u <= v else (v, u)
        cands = wmap.get(key)
        if not cands:
            return False
        if not any(abs(w - c) <= 1e-9 * max(1.0, abs(c)) for c in cands):
            return False
        a, b = _find(par, u), _find(par, v)
        if a == b:
            return False  # cycle or duplicate edge
        par[a] = b
        total += w

    best = _mst_weight(n, edges)
    return total <= best + 1e-9 * max(1.0, abs(best))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
