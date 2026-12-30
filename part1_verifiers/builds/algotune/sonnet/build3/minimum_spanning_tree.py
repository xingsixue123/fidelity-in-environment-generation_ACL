"""Validator for minimum_spanning_tree.

solution = {'mst_edges': [[u, v, w], ...]}. Accepted iff
  * every listed edge is an edge of the input graph (either orientation, weight equal to an input weight of that
    pair within 1e-9), u != v, no edge repeated;
  * the edges form a spanning forest of the input graph: acyclic and number of edges = num_nodes - (#components),
    i.e. a spanning tree when the graph is connected (for a disconnected graph, a minimum spanning forest, which is
    what networkx returns);
  * the total weight equals the minimum possible (Kruskal), tolerance 1e-9 relative.
The "sorted by (u, v)" remark in the task text is NOT enforced (its own example is not sorted); either orientation of
an edge is accepted.
"""
import numpy as np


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


def _as_index(v, n):
    if isinstance(v, (bool, np.bool_)):
        raise ValueError
    if isinstance(v, (int, np.integer)):
        r = int(v)
    else:
        fv = float(v)
        if fv != int(fv):
            raise ValueError
        r = int(fv)
    if not 0 <= r < n:
        raise ValueError
    return r


def is_solution(problem, solution):
    try:
        n = problem["num_nodes"]
        if isinstance(n, (bool, np.bool_)) or int(n) != n or n < 1:
            return False
        n = int(n)
        edges = problem["edges"]
        E = np.asarray(edges, dtype=float).reshape(-1, 3) if len(edges) else np.zeros((0, 3))
        eu = E[:, 0].astype(np.int64)
        ev = E[:, 1].astype(np.int64)
        ew = E[:, 2]
        lo = np.minimum(eu, ev)
        hi = np.maximum(eu, ev)
        # minimum spanning forest weight via Kruskal + number of components
        order = np.argsort(ew, kind="stable")
        dsu = _DSU(n)
        best = 0.0
        taken = 0
        for i in order.tolist():
            if lo[i] != hi[i] and dsu.union(int(lo[i]), int(hi[i])):
                best += ew[i]
                taken += 1
                if taken == n - 1:
                    break
        need = taken  # = n - components

        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        me = solution["mst_edges"]
        if isinstance(me, (str, bytes, dict)) or me is None:
            return False
        weights = {}
        for a, b, w in zip(lo.tolist(), hi.tolist(), ew.tolist()):
            if a != b:
                weights.setdefault((a, b), []).append(w)
        me = list(me) if not isinstance(me, np.ndarray) else [row for row in me]
        if len(me) != need:
            return False
        dsu2 = _DSU(n)
        total = 0.0
        for e in me:
            if isinstance(e, (str, bytes, dict)) or len(e) != 3:
                return False
            u = _as_index(e[0], n)
            v = _as_index(e[1], n)
            w = e[2]
            if isinstance(w, (bool, np.bool_)):
                return False
            w = float(w)
            if u == v or not np.isfinite(w):
                return False
            key = (min(u, v), max(u, v))
            cand = weights.get(key)
            if not cand or min(abs(w - c) for c in cand) > 1e-9 * max(1.0, abs(w)):
                return False
            if not dsu2.union(u, v):  # repeated edge or cycle
                return False
            total += w
        return bool(abs(total - best) <= 1e-9 * max(1.0, abs(best)) + 1e-9)
    except Exception:
        return False
