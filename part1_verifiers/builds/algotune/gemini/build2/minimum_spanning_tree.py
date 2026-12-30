import math
import numpy as np


class _UnionFind:
    def __init__(self, n: int):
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


def _is_exact_int(val) -> bool:
    return not isinstance(val, (bool, np.bool_)) and isinstance(val, (int, np.integer))


def _is_finite_real(val) -> bool:
    if isinstance(val, (bool, np.bool_)):
        return False
    if isinstance(val, (int, float, np.integer, np.floating)):
        return math.isfinite(float(val))
    return False


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "num_nodes" not in problem or "edges" not in problem:
            return False
        if "mst_edges" not in solution:
            return False

        num_nodes_raw = problem["num_nodes"]
        if not _is_exact_int(num_nodes_raw) or int(num_nodes_raw) < 0:
            return False
        num_nodes = int(num_nodes_raw)

        # Build undirected graph matching networkx.Graph semantics (last weight wins if duplicate edges)
        graph_edges = {}
        for e in problem["edges"]:
            if len(e) != 3:
                return False
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if not (0 <= u < num_nodes and 0 <= v < num_nodes) or not math.isfinite(w):
                return False
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            graph_edges[key] = w

        # Compute reference Minimum Spanning Forest (handles disconnected graphs cleanly)
        sorted_edges = sorted(graph_edges.items(), key=lambda kv: (kv[1], kv[0]))
        uf_ref = _UnionFind(num_nodes)
        ref_edge_count = 0
        ref_total_weight = 0.0
        for (u, v), w in sorted_edges:
            if uf_ref.union(u, v):
                ref_edge_count += 1
                ref_total_weight += w

        # Parse candidate mst_edges
        cand_edges = solution["mst_edges"]
        if isinstance(cand_edges, (dict, str, bytes, set)):
            return False
        if isinstance(cand_edges, np.ndarray):
            if cand_edges.ndim == 1 and cand_edges.size == 0:
                cand_list = []
            elif cand_edges.ndim == 2 and cand_edges.shape[1] == 3:
                cand_list = cand_edges.tolist()
            else:
                return False
        elif isinstance(cand_edges, (list, tuple)):
            cand_list = list(cand_edges)
        else:
            return False

        if len(cand_list) != ref_edge_count:
            return False

        uf_cand = _UnionFind(num_nodes)
        seen = set()
        cand_total_weight = 0.0

        for item in cand_list:
            if isinstance(item, np.ndarray):
                if item.ndim != 1 or item.shape[0] != 3:
                    return False
                # Note: float ndarray from 2D array might hold 1.0 instead of 1; check carefully below
                u_raw, v_raw, w_raw = item[0], item[1], item[2]
            elif isinstance(item, (list, tuple)):
                if len(item) != 3:
                    return False
                u_raw, v_raw, w_raw = item[0], item[1], item[2]
            else:
                return False

            # Allow exact int (or exact integer float only if came from homogeneous float ndarray)
            if isinstance(cand_edges, np.ndarray):
                if not (_is_finite_real(u_raw) and _is_finite_real(v_raw) and _is_finite_real(w_raw)):
                    return False
                if float(u_raw) != int(float(u_raw)) or float(v_raw) != int(float(v_raw)):
                    return False
                u, v, w = int(float(u_raw)), int(float(v_raw)), float(w_raw)
            else:
                if not (_is_exact_int(u_raw) and _is_exact_int(v_raw) and _is_finite_real(w_raw)):
                    return False
                u, v, w = int(u_raw), int(v_raw), float(w_raw)

            if not (0 <= u < num_nodes and 0 <= v < num_nodes) or u == v:
                return False

            key = (u, v) if u < v else (v, u)
            if key in seen or key not in graph_edges:
                return False
            seen.add(key)

            expected_w = graph_edges[key]
            if not math.isclose(w, expected_w, rel_tol=1e-6, abs_tol=1e-6):
                return False

            # Must not form a cycle
            if not uf_cand.union(u, v):
                return False
            cand_total_weight += expected_w

        # Verify total weight equals minimum spanning forest weight
        tol = 1e-6 * max(1.0, abs(ref_total_weight))
        if abs(cand_total_weight - ref_total_weight) > tol:
            return False

        return True
    except Exception:
        return False
