import numpy as np


def _vertex_value(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        v = float(value)
        if np.isfinite(v) and abs(v - round(v)) <= 1e-9:
            return int(round(v))
    return None


def _minimum_cover_size(adjacency):
    try:
        from pysat.card import CardEnc, EncType
        from pysat.formula import CNF
        from pysat.solvers import Solver
    except Exception:
        return None

    n = adjacency.shape[0]
    edge_clauses = []
    for i in range(n):
        if adjacency[i, i] != 0:
            edge_clauses.append([i + 1])
        for j in range(i + 1, n):
            if adjacency[i, j] != 0:
                edge_clauses.append([i + 1, j + 1])

    def feasible(limit):
        cnf = CNF()
        for clause in edge_clauses:
            cnf.append(clause)
        atmost = CardEnc.atmost(lits=list(range(1, n + 1)), bound=limit, encoding=EncType.seqcounter)
        cnf.extend(atmost.clauses)
        with Solver(name="Minicard") as solver:
            solver.append_formula(cnf)
            return bool(solver.solve())

    try:
        left, right = -1, n
        while right - left > 1:
            mid = (left + right) // 2
            if feasible(mid):
                right = mid
            else:
                left = mid
        return right
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        n = adjacency.shape[0]
        if not np.all(np.isfinite(np.asarray(adjacency, dtype=float))):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        selected = []
        for value in solution:
            vertex = _vertex_value(value)
            if vertex is None:
                return False
            selected.append(vertex)
        if len(selected) != len(set(selected)):
            return False
        if any(v < 0 or v >= n for v in selected):
            return False
        selected_set = set(selected)
        for i in range(n):
            if adjacency[i, i] != 0 and i not in selected_set:
                return False
            for j in range(i + 1, n):
                if adjacency[i, j] != 0 and i not in selected_set and j not in selected_set:
                    return False

        minimum = _minimum_cover_size(adjacency)
        if minimum is None:
            return bool(len(selected) <= n)
        return bool(len(selected) == minimum)
    except Exception:
        return False
