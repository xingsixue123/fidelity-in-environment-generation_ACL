"""Validator for the minimum_spanning_tree task."""

from __future__ import annotations

import numpy as np


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x: int) -> int:
        parent = self.parent
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        self.components -= 1
        return True


def _parse_node_index(val) -> int | None:
    if isinstance(val, (bool, np.bool_)):
        return None
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        fv = float(val)
        if np.isfinite(fv) and fv == int(fv):
            return int(fv)
    return None


def _parse_weight(val) -> float | None:
    if isinstance(val, (bool, np.bool_)):
        return None
    if isinstance(val, (int, float, np.integer, np.floating)):
        fv = float(val)
        return fv if np.isfinite(fv) else None
    return None


def is_solution(problem, solution) -> bool:
    """Validate Minimum Spanning Tree (or Forest) edges, structure, and minimum total weight."""
    try:
        if not isinstance(problem, dict) or "num_nodes" not in problem or "edges" not in problem:
            return False
        raw_n = problem["num_nodes"]
        if isinstance(raw_n, (bool, np.bool_)) or not isinstance(raw_n, (int, np.integer)):
            return False
        num_nodes = int(raw_n)
        if num_nodes < 0:
            return False

        raw_edges = problem["edges"]
        if not isinstance(raw_edges, (list, tuple, np.ndarray)):
            return False

        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        raw_mst = solution["mst_edges"]
        if not isinstance(raw_mst, (list, tuple, np.ndarray)):
            return False
        if isinstance(raw_mst, np.ndarray) and raw_mst.ndim not in (1, 2):
            return False

        # Build canonical graph edge map (supporting parallel edges by tracking all weights
        # and keeping the minimum weight per undirected pair for Kruskal's MSF).
        min_edge_weight: dict[tuple[int, int], float] = {}
        all_edge_weights: dict[tuple[int, int], list[float]] = {}
        for edge in raw_edges:
            if len(edge) != 3:
                return False
            u = _parse_node_index(edge[0])
            v = _parse_node_index(edge[1])
            w = _parse_weight(edge[2])
            if u is None or v is None or w is None:
                return False
            if not (0 <= u < num_nodes and 0 <= v < num_nodes):
                return False
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            all_edge_weights.setdefault(key, []).append(w)
            if key not in min_edge_weight or w < min_edge_weight[key]:
                min_edge_weight[key] = w

        # Compute exact minimum spanning forest weight and component count via Kruskal.
        uf_ref = _UnionFind(num_nodes)
        ref_weight = 0.0
        for (u, v), w in sorted(min_edge_weight.items(), key=lambda kv: kv[1]):
            if uf_ref.union(u, v):
                ref_weight += w
        expected_edge_count = num_nodes - uf_ref.components

        # Validate candidate MST edges.
        if isinstance(raw_mst, np.ndarray) and raw_mst.size == 0:
            if raw_mst.shape not in ((0,), (0, 3)):
                return False
            mst_list = []
        else:
            mst_list = raw_mst

        if len(mst_list) != expected_edge_count:
            return False

        uf_cand = _UnionFind(num_nodes)
        seen_edges: set[tuple[int, int]] = set()
        cand_weight = 0.0

        for item in mst_list:
            if not isinstance(item, (list, tuple, np.ndarray)) or len(item) != 3:
                return False
            u = _parse_node_index(item[0])
            v = _parse_node_index(item[1])
            w = _parse_weight(item[2])
            if u is None or v is None or w is None:
                return False
            if not (0 <= u < num_nodes and 0 <= v < num_nodes) or u == v:
                return False

            key = (u, v) if u < v else (v, u)
            if key in seen_edges or key not in all_edge_weights:
                return False

            # Reported edge weight must match an actual input edge weight for (u, v).
            tol_w = 1e-6 * max(1.0, abs(w))
            if not any(abs(w - true_w) <= tol_w for true_w in all_edge_weights[key]):
                return False

            # Must remain acyclic (union connects two distinct components).
            if not uf_cand.union(u, v):
                return False

            seen_edges.add(key)
            cand_weight += w

        # Must span every connected component of the original graph.
        if uf_cand.components != uf_ref.components:
            return False

        # Total weight must equal the minimum spanning forest weight.
        tol_total = 1e-5 * max(1.0, abs(ref_weight))
        if abs(cand_weight - ref_weight) > tol_total:
            return False

        return True
    except Exception:
        return False
