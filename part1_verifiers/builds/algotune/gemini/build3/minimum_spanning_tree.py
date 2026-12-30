"""Validator for minimum_spanning_tree."""

from __future__ import annotations

import math
from typing import Any

import numpy as np


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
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
        return True


def _is_int(x: Any) -> bool:
    return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))


def _is_real(x: Any) -> bool:
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "num_nodes" not in problem or "edges" not in problem:
            return False
        if "mst_edges" not in solution:
            return False

        n_raw = problem["num_nodes"]
        if not _is_int(n_raw):
            return False
        num_nodes = int(n_raw)
        if num_nodes < 0:
            return False

        raw_edges = problem["edges"]
        if not isinstance(raw_edges, (list, tuple, np.ndarray)):
            return False

        # Build canonical undirected simple graph matching networkx.Graph semantics
        # (last edge weight wins if parallel edges exist; self-loops ignored for spanning forest)
        edge_weights: dict[tuple[int, int], float] = {}
        for e in raw_edges:
            if len(e) != 3:
                return False
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if not (0 <= u < num_nodes and 0 <= v < num_nodes) or not math.isfinite(w):
                return False
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            edge_weights[key] = w

        sol_edges_raw = solution["mst_edges"]
        if not isinstance(sol_edges_raw, (list, tuple, np.ndarray)):
            return False

        # Compute optimal minimum spanning forest via Kruskal's algorithm
        sorted_graph_edges = sorted(
            ((w, u, v) for (u, v), w in edge_weights.items()),
            key=lambda x: (x[0], x[1], x[2]),
        )
        uf_ref = _UnionFind(num_nodes)
        opt_weight = 0.0
        opt_edge_count = 0
        for w, u, v in sorted_graph_edges:
            if uf_ref.union(u, v):
                opt_weight += w
                opt_edge_count += 1

        # Validate submitted edges
        if len(sol_edges_raw) != opt_edge_count:
            return False

        uf_sol = _UnionFind(num_nodes)
        sol_weight = 0.0
        seen_edges: set[tuple[int, int]] = set()
        for item in sol_edges_raw:
            if not isinstance(item, (list, tuple, np.ndarray)) or len(item) != 3:
                return False
            u_raw, v_raw, w_raw = item[0], item[1], item[2]
            if not (_is_int(u_raw) and _is_int(v_raw) and _is_real(w_raw)):
                return False
            u, v, w = int(u_raw), int(v_raw), float(w_raw)
            if not math.isfinite(w):
                return False
            if not (0 <= u < num_nodes and 0 <= v < num_nodes) or u == v:
                return False

            key = (u, v) if u < v else (v, u)
            if key not in edge_weights or key in seen_edges:
                return False
            seen_edges.add(key)

            true_w = edge_weights[key]
            if abs(w - true_w) > 1e-6 * max(1.0, abs(true_w)):
                return False

            # Must be acyclic (no cycles in spanning forest)
            if not uf_sol.union(u, v):
                return False
            sol_weight += true_w

        # Verify total weight equals optimal MST/MSF weight
        weight_tol = 1e-5 * max(1.0, abs(opt_weight))
        if abs(sol_weight - opt_weight) > weight_tol:
            return False

        return True
    except Exception:
        return False
