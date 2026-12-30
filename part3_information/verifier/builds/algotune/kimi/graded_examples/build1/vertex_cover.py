import numbers
import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _minimum_size(adjacency):
    n = len(adjacency)
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if adjacency[i][j]]
    if not edges:
        return 0
    def clauses_for(bound):
        cnf = CNF()
        for i, j in edges:
            cnf.append([i + 1, j + 1])
        cnf.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=bound, encoding=EncType.seqcounter).clauses)
        return cnf
    low, high = 0, n
    while low < high:
        middle = (low + high) // 2
        with Solver(name="Minicard") as solver:
            solver.append_formula(clauses_for(middle))
            feasible = solver.solve()
        if feasible:
            high = middle
        else:
            low = middle + 1
    return low


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        n = adjacency.shape[0]
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        if any(isinstance(node, (bool, np.bool_)) or not isinstance(node, numbers.Integral) for node in solution):
            return False
        selected = [int(node) for node in solution]
        if len(set(selected)) != len(selected) or any(node < 0 or node >= n for node in selected):
            return False
        chosen = set(selected)
        for i in range(n):
            for j in range(i + 1, n):
                if adjacency[i, j] and i not in chosen and j not in chosen:
                    return False
        return len(chosen) == _minimum_size(adjacency)
    except Exception:
        return False
