import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _at_most(adjacency, bound):
    n = len(adjacency)
    formula = CNF()
    for i in range(n):
        for j in range(i, n):
            if adjacency[i][j] != 0:
                formula.append([i + 1, j + 1])
    formula.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=bound, encoding=EncType.seqcounter).clauses)
    with Solver(name="Minicard") as solver:
        solver.append_formula(formula)
        return bool(solver.solve())


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        n = adjacency.shape[0]
        if adjacency.shape != (n, n) or not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        if any(isinstance(node, (bool, np.bool_)) or int(node) != float(node) for node in solution):
            return False
        selected = {int(node) for node in solution}
        if len(selected) != len(solution) or any(node < 0 or node >= n for node in selected):
            return False
        for i in range(n):
            for j in range(i, n):
                if adjacency[i, j] != 0 and i not in selected and j not in selected:
                    return False
        if not selected:
            optimum = 0
        else:
            low, high = 0, len(selected)
            while low < high:
                middle = (low + high) // 2
                if _at_most(adjacency, middle):
                    high = middle
                else:
                    low = middle + 1
            optimum = low
        return len(selected) == optimum
    except Exception:
        return False
