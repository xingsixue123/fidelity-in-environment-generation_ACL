import numbers
import numpy as np


def _components(num_nodes, edges):
    parent = list(range(num_nodes))

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for first, second, _ in edges:
        root_first, root_second = find(first), find(second)
        if root_first != root_second:
            parent[root_first] = root_second
    return parent, find


def is_solution(problem, solution) -> bool:
    try:
        num_nodes = int(problem["num_nodes"])
        original = []
        weights = {}
        for edge in problem["edges"]:
            if len(edge) != 3:
                return False
            first, second = sorted((int(edge[0]), int(edge[1])))
            weight = float(edge[2])
            original.append((first, second, weight))
            weights[(first, second)] = weight
        raw_edges = list(solution["mst_edges"])
        parent, find = _components(num_nodes, original)
        component_count = len({find(node) for node in range(num_nodes)})
        if len(raw_edges) != num_nodes - component_count:
            return False
        selected = []
        seen = set()
        for edge in raw_edges:
            if len(edge) != 3:
                return False
            if not isinstance(edge[0], numbers.Integral) or not isinstance(edge[1], numbers.Integral):
                return False
            if isinstance(edge[0], (bool, np.bool_)) or isinstance(edge[1], (bool, np.bool_)):
                return False
            if not isinstance(edge[2], numbers.Real) or isinstance(edge[2], (bool, np.bool_)):
                return False
            first, second = sorted((int(edge[0]), int(edge[1])))
            weight = float(edge[2])
            pair = (first, second)
            if pair not in weights or pair in seen or not np.isfinite(weight):
                return False
            if not np.isclose(weight, weights[pair], rtol=1e-8, atol=1e-8):
                return False
            seen.add(pair)
            selected.append((first, second, weights[pair]))
        if [(first, second) for first, second, _ in selected] != sorted((first, second) for first, second, _ in selected):
            return False
        selected_parent, selected_find = _components(num_nodes, selected)
        for first, second, _ in original:
            if selected_find(first) != selected_find(second):
                return False
        tree_parent, tree_find = _components(num_nodes, [])
        expected_weight = 0.0
        for first, second, weight in sorted(original, key=lambda edge: edge[2]):
            root_first, root_second = tree_find(first), tree_find(second)
            if root_first != root_second:
                tree_parent[root_first] = root_second
                expected_weight += weight
        selected_weight = sum(weight for _, _, weight in selected)
        return bool(abs(selected_weight - expected_weight) <= 1e-8 * max(1.0, abs(expected_weight)))
    except Exception:
        return False
