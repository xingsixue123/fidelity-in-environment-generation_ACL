import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _reference_cover(adjacency):
    n = len(adjacency)

    def formula(bound):
        cnf = CNF()
        for i in range(n):
            for j in range(i + 1, n):
                if adjacency[i][j] == 1:
                    cnf.append([i + 1, j + 1])
        cnf.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=bound, encoding=EncType.seqcounter).clauses)
        return cnf

    with Solver(name="Minicard") as solver:
        solver.append_formula(formula(0))
        if solver.solve():
            model = solver.get_model()
            return [i for i in range(n) if model[i] > 0]
    left, right = 0, n
    selected = list(range(n))
    while right > left:
        if right == left + 1:
            return selected
        middle = (right + left) // 2
        with Solver(name="Minicard") as solver:
            solver.append_formula(formula(middle))
            if solver.solve():
                model = solver.get_model()
                selected = [i for i in range(n) if model[i] > 0]
                right = len(selected)
            else:
                left = middle
    return selected


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        n = len(adjacency)
        selected = []
        for vertex in solution:
            if isinstance(vertex, (bool, np.bool_)):
                return False
            index = int(vertex)
            if float(vertex) != index or not 0 <= index < n:
                return False
            selected.append(index)
        if len(set(selected)) != len(selected):
            return False
        covered = np.zeros((n, n), dtype=bool)
        covered[selected, :] = True
        covered[:, selected] = True
        if np.any((adjacency != 0) & ~covered):
            return False
        return len(selected) <= len(_reference_cover(problem))
    except BaseException:
        return False
