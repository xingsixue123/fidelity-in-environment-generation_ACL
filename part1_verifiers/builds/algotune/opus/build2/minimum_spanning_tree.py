"""Validator for the minimum_spanning_tree task.

Solution: {"mst_edges": [[u, v, w], ...]}.  Accepted iff every listed edge is an edge of the input graph
(either orientation) with its correct weight, there are no duplicate edges or cycles, the edges span
every connected component of the graph (a spanning forest if the graph is disconnected, as networkx
returns), and the total weight equals the minimum.  Edge order is not checked (the description's own
example is not sorted by (u, v)).  For repeated input pairs the last listed weight is used, matching
networkx.Graph.add_edge semantics of the reference.
"""
import numbers

import numpy as np

W_TOL = 1e-6     # reported weight must match the input weight


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        return None
    if isinstance(x, (numbers.Integral, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and float(x).is_integer():
        return int(x)
    return None


def _check(problem, solution):
    n = int(problem["num_nodes"])
    edges = problem["edges"]
    weights = {}
    for e in edges:
        u, v, w = int(e[0]), int(e[1]), float(e[2])
        if u == v:
            continue
        key = (u, v) if u < v else (v, u)
        weights[key] = w            # last one wins (networkx semantics)

    # optimum (Kruskal) and component count
    dsu = _DSU(n)
    opt = 0.0
    for key, w in sorted(weights.items(), key=lambda kv: kv[1]):
        if dsu.union(key[0], key[1]):
            opt += w
    n_comp = len({dsu.find(i) for i in range(n)})

    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    sol_edges = solution["mst_edges"]
    if sol_edges is None or isinstance(sol_edges, (str, bytes, dict)):
        return False
    sol_edges = list(sol_edges)
    if len(sol_edges) != n - n_comp:
        return False

    dsu2 = _DSU(n)
    seen = set()
    total = 0.0
    for e in sol_edges:
        if isinstance(e, (str, bytes, dict)) or len(e) != 3:
            return False
        u, v = _as_int(e[0]), _as_int(e[1])
        if u is None or v is None or not (0 <= u < n and 0 <= v < n) or u == v:
            return False
        w_rep = e[2]
        if isinstance(w_rep, (bool, np.bool_)) or not isinstance(w_rep, (numbers.Real, np.integer, np.floating)):
            return False
        w_rep = float(w_rep)
        key = (u, v) if u < v else (v, u)
        if key not in weights or key in seen:
            return False
        seen.add(key)
        w = weights[key]
        if not (abs(w_rep - w) <= W_TOL * max(1.0, abs(w))):
            return False
        if not dsu2.union(u, v):
            return False              # cycle
        total += w
    # n - n_comp acyclic edges inside the graph's components => spanning forest
    if not (total <= opt + 1e-9 * max(1.0, abs(opt))):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
