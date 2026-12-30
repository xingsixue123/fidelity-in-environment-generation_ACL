import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1] or not np.all(np.isfinite(adjacency)):
            return False
        n = len(adjacency)
        if np.any((adjacency != 0) & (adjacency != 1)):
            return False
        edges = [(i, j) for i in range(n) for j in range(i + 1, n) if adjacency[i, j] == 1 or adjacency[j, i] == 1]
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        selected = []
        for value in solution:
            if isinstance(value, (bool, np.bool_)) or int(value) != value:
                return False
            node = int(value)
            if node < 0 or node >= n or node in selected:
                return False
            selected.append(node)
        selected_set = set(selected)
        if any(not (i in selected_set or j in selected_set) for i, j in edges):
            return False
        if not edges:
            return not selected
        rows = np.arange(len(edges))
        cols_i = np.array([edge[0] for edge in edges], dtype=int)
        cols_j = np.array([edge[1] for edge in edges], dtype=int)
        matrix = coo_matrix((np.ones(len(edges)), (rows, cols_i)), shape=(len(edges), n))
        matrix += coo_matrix((np.ones(len(edges)), (rows, cols_j)), shape=(len(edges), n))
        result = milp(
            np.ones(n),
            integrality=np.ones(n),
            bounds=Bounds(0.0, 1.0),
            constraints=LinearConstraint(matrix.tocsr(), np.ones(len(edges)), np.full(len(edges), np.inf)),
        )
        if not result.success:
            return False
        return len(selected) <= int(round(float(result.fun)))
    except Exception:
        return False
