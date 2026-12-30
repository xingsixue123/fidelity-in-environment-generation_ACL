"""Validator for minimum_spanning_tree.

solution = {"mst_edges": [[u, v, w], ...]} as Python lists/tuples (numpy arrays are rejected: the
owner's validator errors on them). Accept iff
  * every entry is [u, v, w] with integral u != v in range (ints or integral floats) and w equal to the
    graph's weight of edge {u, v} (rel tol 1e-12); either orientation of an edge is allowed,
  * the list is sorted ascending by (min(u,v), max(u,v)) and has no duplicate edge,
  * the edges form a spanning forest with the maximum number of edges (n - #components; a spanning
    tree for a connected graph), and
  * the total weight equals the minimum spanning weight (Kruskal) within 1e-9 relative.
Any minimum spanning tree is accepted when ties make it non-unique.
"""
import math
from numbers import Real

import numpy as np


def _find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def _as_index(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        fv = float(v)
        if math.isfinite(fv) and fv == int(fv):
            return int(fv)
    return None


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edges = problem["edges"]
        wmap = {}
        for e in edges:
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if u == v:
                continue
            wmap[(min(u, v), max(u, v))] = w

        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        mst = solution["mst_edges"]
        if not isinstance(mst, (list, tuple)):
            return False

        # optimum (Kruskal, stable order)
        parent = list(range(n))
        best = 0.0
        n_tree = 0
        for (a, b), w in sorted(wmap.items(), key=lambda kv: kv[1]):
            ra, rb = _find(parent, a), _find(parent, b)
            if ra != rb:
                parent[ra] = rb
                best += w
                n_tree += 1

        if len(mst) != n_tree:
            return False
        parent = list(range(n))
        total = 0.0
        prev = None
        for e in mst:
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u = _as_index(e[0])
            v = _as_index(e[1])
            w = e[2]
            if u is None or v is None:
                return False
            if isinstance(w, (bool, np.bool_)) or not isinstance(w, (Real, np.integer, np.floating)):
                return False
            w = float(w)
            if not math.isfinite(w):
                return False
            if u == v or not (0 <= u < n and 0 <= v < n):
                return False
            key = (min(u, v), max(u, v))
            if key not in wmap:
                return False
            gw = wmap[key]
            if abs(w - gw) > 1e-12 * max(1.0, abs(gw)):
                return False
            if prev is not None and key <= prev:
                return False  # unsorted or duplicate
            prev = key
            ru, rv = _find(parent, u), _find(parent, v)
            if ru == rv:
                return False  # cycle
            parent[ru] = rv
            total += gw
        return bool(total <= best + 1e-9 * max(1.0, abs(best)))
    except Exception:
        return False
