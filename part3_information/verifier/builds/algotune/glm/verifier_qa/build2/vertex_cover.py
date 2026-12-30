import numpy as np

from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def minimum_cover(adjacency):
    n = len(adjacency)
    if all(adjacency[i][j] == 0 for i in range(n) for j in range(i + 1, n)):
        return 0
    left, right = 0, n
    while right > left + 1:
        middle = (left + right) // 2
        cnf = CNF()
        for i in range(n):
            for j in range(i + 1, n):
                if adjacency[i][j] == 1:
                    cnf.append([i + 1, j + 1])
        cnf.extend(CardEnc.atmost(list(range(1, n + 1)), bound=middle, encoding=EncType.seqcounter).clauses)
        with Solver(name="Minicard") as solver:
            solver.append_formula(cnf)
            if solver.solve():
                right = middle
            else:
                left = middle
    return right


def is_solution(problem, solution):
    try:
        if not isinstance(solution, list):
            return False
        n = len(problem)
        selected = []
        for value in solution:
            if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)):
                return False
            if not isinstance(value, int) and not float(value).is_integer():
                return False
            index = int(value)
            if not 0 <= index < n or index in selected:
                return False
            selected.append(index)
        for i in range(n):
            for j in range(i + 1, n):
                if problem[i][j] == 1 and i not in selected and j not in selected:
                    return False
        return len(selected) == minimum_cover(problem)
    except Exception:
        return False
