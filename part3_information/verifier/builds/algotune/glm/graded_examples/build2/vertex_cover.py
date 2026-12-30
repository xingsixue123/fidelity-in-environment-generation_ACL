import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1] or not np.array_equal(adjacency, adjacency.T):
            return False
        n = adjacency.shape[0]
        values = np.asarray(solution)
        if values.ndim != 1:
            return False
        integer_values = np.rint(values)
        if np.any(np.abs(values - integer_values) > 1e-9):
            return False
        integer_values = integer_values.astype(int)
        if len(integer_values) != len(set(integer_values.tolist())) or np.any(integer_values < 0) or np.any(integer_values >= n):
            return False
        selected = set(integer_values.tolist())
        for u in range(n):
            for v in range(u + 1, n):
                if adjacency[u, v] and u not in selected and v not in selected:
                    return False
        from pysat.card import CardEnc, EncType
        from pysat.formula import CNF
        from pysat.solvers import Solver
        left, right = -1, n
        cnf = CNF()
        for u in range(n):
            for v in range(u + 1, n):
                if adjacency[u, v]:
                    cnf.append([u + 1, v + 1])
        at_most_zero = CardEnc.atmost(lits=list(range(1, n + 1)), bound=0, encoding=EncType.seqcounter)
        cnf.extend(at_most_zero.clauses)
        with Solver(name="Minicard") as solver:
            solver.append_formula(cnf)
            if solver.solve():
                return len(selected) == 0
        while right - left > 1:
            middle = (left + right) // 2
            cnf = CNF()
            for u in range(n):
                for v in range(u + 1, n):
                    if adjacency[u, v]:
                        cnf.append([u + 1, v + 1])
            cnf.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=middle, encoding=EncType.seqcounter).clauses)
            with Solver(name="Minicard") as solver:
                solver.append_formula(cnf)
                if solver.solve():
                    right = middle
                else:
                    left = middle
        return len(selected) == right
    except Exception:
        return False
