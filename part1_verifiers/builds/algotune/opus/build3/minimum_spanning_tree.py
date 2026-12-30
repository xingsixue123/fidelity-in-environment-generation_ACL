"""Validator for the minimum_spanning_tree task.

Accepted: {"mst_edges": E} where E is a list (or array) of [u, v, weight] triples such that
  * every (u, v) is an edge of the input graph (either orientation) and weight equals that edge's weight
    (1e-9 relative tolerance; with parallel edges any of their weights),
  * no edge is listed twice, the edges contain no cycle, and there are n - c of them (c = number of connected
    components of the input graph), i.e. they form a spanning tree (spanning forest if disconnected),
  * the total weight equals the minimum spanning tree/forest weight (Kruskal) up to 1e-9 relative.
Any minimum spanning tree is accepted (ties); edge order and endpoint order within an edge are not checked
(the description's text and example disagree on the ordering).
"""
import numbers

import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        p = self.p
        root = x
        while p[root] != root:
            root = p[root]
        while p[x] != root:
            p[x], x = root, p[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def _as_int(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)) and np.isfinite(v) and float(v) == int(v):
        return int(v)
    return None


def _as_float(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (numbers.Real, np.integer, np.floating)):
        f = float(v)
        return f if np.isfinite(f) else None
    return None


def _check(problem, solution):
    n = int(problem["num_nodes"])
    edges = problem["edges"]
    weights = {}
    us, vs, ws = [], [], []
    for e in edges:
        u, v, w = int(e[0]), int(e[1]), float(e[2])
        if u == v:
            continue
        key = (u, v) if u < v else (v, u)
        weights.setdefault(key, []).append(w)
        us.append(key[0]); vs.append(key[1]); ws.append(w)

    # reference: Kruskal minimum spanning forest weight and number of components
    order = np.argsort(np.asarray(ws, dtype=np.float64), kind="stable")
    dsu = _DSU(n)
    best = 0.0
    n_tree_edges = 0
    for i in order.tolist():
        if dsu.union(us[i], vs[i]):
            best += ws[i]
            n_tree_edges += 1
    wscale = max(1.0, float(np.sum(np.abs(ws)))) if ws else 1.0

    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    sol = solution["mst_edges"]
    if isinstance(sol, np.ndarray):
        if sol.ndim != 2 or (sol.size and sol.shape[1] != 3):
            return False
        sol = sol.tolist()
    if not isinstance(sol, (list, tuple)):
        return False
    if len(sol) != n_tree_edges:
        return False
    dsu = _DSU(n)
    total = 0.0
    seen = set()
    for e in sol:
        if isinstance(e, np.ndarray):
            e = e.tolist()
        if not isinstance(e, (list, tuple)) or len(e) != 3:
            return False
        u, v, w = _as_int(e[0]), _as_int(e[1]), _as_float(e[2])
        if u is None or v is None or w is None:
            return False
        if not (0 <= u < n and 0 <= v < n) or u == v:
            return False
        key = (u, v) if u < v else (v, u)
        if key in seen or key not in weights:
            return False
        seen.add(key)
        match = [x for x in weights[key] if abs(x - w) <= 1e-9 * max(1.0, abs(x))]
        if not match:
            return False
        total += match[0]
        if not dsu.union(u, v):
            return False  # cycle
    return total <= best + 1e-9 * wscale
