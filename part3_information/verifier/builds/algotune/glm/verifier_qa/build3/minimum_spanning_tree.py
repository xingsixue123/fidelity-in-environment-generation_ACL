import numbers

import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        num_nodes = int(problem["num_nodes"])
        edges = problem["edges"]
        graph = nx.Graph()
        graph.add_nodes_from(range(num_nodes))
        for edge in edges:
            graph.add_edge(int(edge[0]), int(edge[1]), weight=float(edge[2]))
        reference = []
        for u, v, data in nx.minimum_spanning_edges(graph, data=True):
            if u > v:
                u, v = v, u
            reference.append([u, v, float(data["weight"])])
        reference.sort(key=lambda edge: (edge[0], edge[1]))
        answer = solution["mst_edges"]
        if not isinstance(answer, list) or len(answer) != len(reference):
            return False
        normalized = []
        original_edges = []
        for edge in answer:
            if not isinstance(edge, (list, tuple)) or len(edge) != 3:
                return False
            if not all(isinstance(value, numbers.Real) or isinstance(value, np.number) for value in edge):
                return False
            u, v = float(edge[0]), float(edge[1])
            if not u.is_integer() or not v.is_integer():
                return False
            u, v = int(u), int(v)
            if u >= v:
                return False
            normalized.append([u, v, float(edge[2])])
            original_edges.append((u, v))
        normalized.sort(key=lambda edge: (edge[0], edge[1]))
        if original_edges != sorted(original_edges, key=lambda edge: edge[:2]):
            return False
        for answer_edge, reference_edge in zip(normalized, reference):
            if answer_edge[0] != reference_edge[0] or answer_edge[1] != reference_edge[1]:
                return False
            if abs(answer_edge[2] - reference_edge[2]) > 1e-8 + 1e-6 * abs(reference_edge[2]):
                return False
        return True
    except Exception:
        return False
