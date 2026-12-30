"""Validator for minimum_spanning_tree.

Solution {"mst_edges": [[u, v, w], ...]} - a Python list (or tuple) of 3-element lists/tuples.  numpy arrays are
rejected, as the owner's validator does (the description asks for lists).  Checks: every edge is an edge of the
input graph (either orientation) with exactly its input weight (tolerance 1e-12 relative); the list is sorted in
strictly ascending order by (min(u,v), max(u,v)) (so no duplicates); it has num_nodes - #components edges and no
cycle (i.e. it is a spanning tree / spanning forest of each component); and its total weight equals the minimum
spanning forest weight (Kruskal) up to 1e-9 relative.  Any MST is accepted when ties allow several.
"""
import math
import numbers

import numpy as np

_W_RTOL = 1e-12
_SUM_RTOL = 1e-9


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        return None
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and math.isfinite(x) and float(x).is_integer():
        return int(x)
    return None


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        p = self.p
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def _check(problem, solution):
    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    edges_out = solution["mst_edges"]
    if not isinstance(edges_out, (list, tuple)):
        return False
    n = int(problem["num_nodes"])
    graph = {}
    for e in problem["edges"]:
        u, v, w = int(e[0]), int(e[1]), float(e[2])
        if u == v:
            continue
        key = (min(u, v), max(u, v))
        graph.setdefault(key, []).append(w)

    # minimum spanning forest by Kruskal
    allw = sorted((w, k) for k, ws in graph.items() for w in ws)
    dsu = _DSU(n)
    msf_w = 0.0
    msf_cnt = 0
    for w, (u, v) in allw:
        if dsu.union(u, v):
            msf_w += w
            msf_cnt += 1

    if len(edges_out) != msf_cnt:
        return False
    dsu = _DSU(n)
    total = 0.0
    prev = None
    for e in edges_out:
        if not isinstance(e, (list, tuple)) or len(e) != 3:
            return False
        u, v = _as_int(e[0]), _as_int(e[1])
        if u is None or v is None:
            return False
        w = e[2]
        if isinstance(w, (bool, np.bool_)) or not isinstance(w, numbers.Real):
            return False
        w = float(w)
        if not math.isfinite(w):
            return False
        if not (0 <= u < n and 0 <= v < n) or u == v:
            return False
        key = (min(u, v), max(u, v))
        if prev is not None and not key > prev:
            return False
        prev = key
        ws = graph.get(key)
        if ws is None or not any(abs(w - x) <= _W_RTOL * max(1.0, abs(x)) for x in ws):
            return False
        if not dsu.union(u, v):
            return False
        total += w
    return abs(total - msf_w) <= _SUM_RTOL * max(1.0, abs(msf_w))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
