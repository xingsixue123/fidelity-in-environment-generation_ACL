"""Validator for the minimum spanning tree task."""
import numpy as np


def _find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def _union(parent, rank, a, b):
    ra, rb = _find(parent, a), _find(parent, b)
    if ra == rb:
        return False
    if rank[ra] < rank[rb]:
        ra, rb = rb, ra
    parent[rb] = ra
    if rank[ra] == rank[rb]:
        rank[ra] += 1
    return True


def _reference(num_nodes, edge_list):
    """Kruskal minimum spanning forest: returns (weight, number_of_components)."""
    parent = list(range(num_nodes))
    rank = [0] * num_nodes
    total = 0.0
    for u, v, w in sorted(edge_list, key=lambda e: e[2]):
        if _union(parent, rank, u, v):
            total += w
    roots = {_find(parent, i) for i in range(num_nodes)}
    return total, len(roots)


def is_solution(problem, solution) -> bool:
    try:
        num_nodes = int(problem["num_nodes"])
        raw_edges = problem["edges"]
        if num_nodes < 2:
            # Degenerate graph: an empty forest is the only answer.
            edges_out = solution["mst_edges"]
            return len(edges_out) == 0

        edge_weight = {}
        edge_list = []
        for e in raw_edges:
            uf, vf = float(e[0]), float(e[1])
            if abs(uf - round(uf)) > 1e-9 or abs(vf - round(vf)) > 1e-9:
                continue
            u = int(round(uf)); v = int(round(vf)); w = float(e[2])
            if u < 0 or v < 0 or u >= num_nodes or v >= num_nodes or u == v:
                continue
            key = (min(u, v), max(u, v))
            if key not in edge_weight or w < edge_weight[key]:
                edge_weight[key] = w
        for (u, v), w in edge_weight.items():
            edge_list.append((u, v, w))

        ref_weight, comp_count = _reference(num_nodes, edge_list)
        expected_edge_count = num_nodes - comp_count

        out_edges = solution["mst_edges"]
        if len(out_edges) != expected_edge_count:
            return False

        parent = list(range(num_nodes))
        rank = [0] * num_nodes
        user_weight = 0.0
        for e in out_edges:
            if len(e) != 3:
                return False
            uf, vf, w = float(e[0]), float(e[1]), float(e[2])
            if not (np.isfinite(uf) and np.isfinite(vf) and np.isfinite(w)):
                return False
            if abs(uf - round(uf)) > 1e-9 or abs(vf - round(vf)) > 1e-9:
                return False
            u = int(round(uf)); v = int(round(vf))
            if u < 0 or v < 0 or u >= num_nodes or v >= num_nodes or u == v:
                return False
            key = (min(u, v), max(u, v))
            if key not in edge_weight:
                return False
            if abs(w - edge_weight[key]) > 1e-9 * max(1.0, abs(edge_weight[key])):
                return False
            # Acyclic: every added edge must join two distinct components.
            if not _union(parent, rank, u, v):
                return False
            user_weight += w

        return user_weight <= ref_weight + 1e-6 * max(1.0, abs(ref_weight)) + 1e-9
    except Exception:
        return False
