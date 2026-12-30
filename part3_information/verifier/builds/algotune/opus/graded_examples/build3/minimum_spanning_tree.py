"""Validator for minimum_spanning_tree.

Accepted iff solution["mst_edges"] is a Python list (or tuple) of [u, v, weight] entries (lists/tuples, not numpy
arrays) such that: each entry is an edge of the input graph with u < v and the input weight (to 1e-9), the entries
are sorted ascending by (u, v) with no duplicates, they form a spanning tree (spanning forest of the same
components if the graph is disconnected), and the total weight equals the minimum spanning tree weight.
Any minimum spanning tree is accepted when ties make it non-unique.
"""
import numpy as np

_WTOL = 1e-9


def _is_int(x):
    return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))


def _is_real(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def _find(parent, a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a


def _check(problem, solution):
    n = int(problem["num_nodes"])
    edges = problem["edges"]
    weights = {}
    for (u, v, w) in edges:
        u, v, w = int(u), int(v), float(w)
        if u == v:
            continue
        key = (min(u, v), max(u, v))
        weights.setdefault(key, []).append(w)

    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    mst = solution["mst_edges"]
    if not isinstance(mst, (list, tuple)):
        return False

    # optimal weight and component count (Kruskal on the input)
    parent = list(range(n))
    opt = 0.0
    n_comp = n
    for (u, v), ws in sorted(weights.items(), key=lambda kv: min(kv[1])):
        a, b = _find(parent, u), _find(parent, v)
        if a != b:
            parent[a] = b
            opt += min(ws)
            n_comp -= 1
    if len(mst) != n - n_comp:
        return False

    parent = list(range(n))
    total = 0.0
    prev = None
    for e in mst:
        if not isinstance(e, (list, tuple)) or len(e) != 3:
            return False
        u, v, w = e
        if not (_is_int(u) and _is_int(v) and _is_real(w)):
            return False
        u, v, w = int(u), int(v), float(w)
        if not (0 <= u < v < n) or not np.isfinite(w):
            return False
        if prev is not None and (u, v) <= prev:
            return False
        prev = (u, v)
        ws = weights.get((u, v))
        if ws is None or not any(abs(w - x) <= _WTOL * max(1.0, abs(x)) for x in ws):
            return False
        a, b = _find(parent, u), _find(parent, v)
        if a == b:
            return False
        parent[a] = b
        total += w
    return bool(total <= opt + _WTOL * max(1.0, abs(opt)) * max(1, n))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
