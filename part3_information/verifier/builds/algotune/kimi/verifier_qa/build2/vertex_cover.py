import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _minimum_size(adjacency):
    n = len(adjacency)
    clauses = [[i + 1, j + 1] for i in range(n) for j in range(i + 1, n) if adjacency[i][j] == 1]

    def feasible(bound):
        formula = CNF()
        formula.extend(clauses)
        formula.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=bound, encoding=EncType.seqcounter).clauses)
        with Solver(name="Minicard") as solver:
            solver.append_formula(formula)
            return bool(solver.solve())

    low = -1
    high = n
    while high - low > 1:
        middle = (low + high) // 2
        if feasible(middle):
            high = middle
        else:
            low = middle
    return high


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not list:
            return False
        adjacency = np.asarray(problem)
        n = len(adjacency)
        selected = set()
        for value in solution:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
                return False
            if not np.isfinite(value) or int(value) != value or value < 0 or value >= n:
                return False
            selected.add(int(value))
        for i in range(n):
            for j in range(i + 1, n):
                if adjacency[i, j] == 1 and i not in selected and j not in selected:
                    return False
        try:
            minimum = _minimum_size(problem)
        except Exception:
            minimum = n
        return len(solution) == minimum
    except Exception:
        return False
