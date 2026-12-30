"""Validator for the minimum_spanning_tree task.

`mst_edges` must be a list of [u, v, w] triples such that
  * every triple is an edge of the input graph (either orientation) carrying that edge's weight,
  * no edge is repeated and the edges form a spanning forest of the input graph (acyclic, n - #components edges,
    i.e. a spanning tree when the graph is connected),
  * the total weight equals the minimum spanning forest weight (any MST is accepted when there are ties).
Edge order is not enforced (the description's own example is not sorted by (u, v)).
"""
import math

import numpy as np


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        raise TypeError
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and math.isfinite(float(x)) and float(x) == int(x):
        return int(x)
    raise TypeError


def _as_float(x):
    if isinstance(x, (bool, np.bool_, str, bytes)):
        raise TypeError
    v = float(x)
    if not math.isfinite(v):
        raise ValueError
    return v


def _find(par, a):
    root = a
    while par[root] != root:
        root = par[root]
    while par[a] != root:
        par[a], a = root, par[a]
    return root


def is_solution(problem, solution) -> bool:
    try:
        return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    n = int(problem["num_nodes"])
    edges = problem["edges"]
    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    cand = solution["mst_edges"]
    if cand is None or isinstance(cand, (str, bytes, dict, set)):
        return False
    if isinstance(cand, np.ndarray):
        if cand.size == 0:
            cand = []
        elif cand.ndim != 2 or cand.shape[1] != 3:
            return False
        else:
            cand = cand.tolist()
    if not isinstance(cand, (list, tuple)):
        return False
    cand = list(cand)

    # input graph (vectorised): sorted (key, weight) arrays, key = min(u,v) * n + max(u,v)
    E = np.asarray(edges, dtype=np.float64)
    if E.size == 0:
        E = E.reshape(0, 3)
    if E.ndim != 2 or E.shape[1] != 3:
        return False
    U = E[:, 0].astype(np.int64)
    V = E[:, 1].astype(np.int64)
    W = E[:, 2]
    lo = np.minimum(U, V)
    hi = np.maximum(U, V)
    keep = lo != hi
    lo, hi, W = lo[keep], hi[keep], W[keep]
    keys = lo * n + hi
    order = np.lexsort((W, keys))
    keys_s = keys[order]
    W_s = W[order]
    first = np.ones(len(keys_s), dtype=bool)
    first[1:] = keys_s[1:] != keys_s[:-1]
    ukeys = keys_s[first]
    wmin = W_s[first]

    # minimum spanning forest weight and number of components
    if len(ukeys) and np.all(wmin > 0):
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import connected_components, minimum_spanning_tree
        G = csr_matrix((wmin, (ukeys // n, ukeys % n)), shape=(n, n))
        best = float(minimum_spanning_tree(G).sum())
        comps = int(connected_components(G, directed=False)[0])
    else:
        par = list(range(n))
        best = 0.0
        comps = n
        for idx in np.argsort(wmin, kind="stable"):
            a, b = _find(par, int(ukeys[idx] // n)), _find(par, int(ukeys[idx] % n))
            if a != b:
                par[a] = b
                best += float(wmin[idx])
                comps -= 1
    need = n - comps

    if len(cand) != need:
        return False
    par = list(range(n))
    seen = set()
    total = 0.0
    for e in cand:
        if isinstance(e, (str, bytes, dict, set)):
            return False
        if not isinstance(e, (list, tuple, np.ndarray)):
            return False
        e = list(e)
        if len(e) != 3:
            return False
        u, v = _as_int(e[0]), _as_int(e[1])
        w = _as_float(e[2])
        if not (0 <= u < n and 0 <= v < n) or u == v:
            return False
        key = min(u, v) * n + max(u, v)
        if key in seen:
            return False
        seen.add(key)
        i0 = int(np.searchsorted(keys_s, key, side="left"))
        i1 = int(np.searchsorted(keys_s, key, side="right"))
        match = [x for x in W_s[i0:i1].tolist() if abs(x - w) <= 1e-9 * max(1.0, abs(x))]
        if not match:
            return False
        total += min(match)
        a, b = _find(par, u), _find(par, v)
        if a == b:
            return False  # cycle
        par[a] = b
    return total <= best + 1e-9 * max(1.0, abs(best))
