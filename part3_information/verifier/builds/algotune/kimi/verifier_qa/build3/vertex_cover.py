import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _reference(adjacency):
    n = len(adjacency)

    def formula(bound):
        cnf = CNF()
        for i in range(n):
            for j in range(i + 1, n):
                if adjacency[i][j] == 1:
                    cnf.append([i + 1, j + 1])
        cnf.extend(CardEnc.atmost(lits=[i + 1 for i in range(n)], bound=bound, encoding=EncType.seqcounter).clauses)
        return cnf

    try:
        with Solver(name='Minicard') as solver:
            solver.append_formula(formula(0))
            if solver.solve():
                model = solver.get_model()
                if model:
                    return [i for i in range(n) if model[i] > 0]
        left, right = 0, n
        selected = list(range(n))
        while right > left:
            if right == left + 1:
                return selected
            middle = (right + left) // 2
            with Solver(name='Minicard') as solver:
                solver.append_formula(formula(middle))
                sat = solver.solve()
                model = solver.get_model() if sat else None
                if model:
                    selected = [i for i in range(n) if model[i] > 0]
                    right = len(selected)
                else:
                    left = middle
        return selected
    except BaseException:
        return list(range(n))


def _check(problem, solution):
    adjacency = np.asarray(problem)
    if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
        return False
    if not isinstance(solution, (list, tuple, np.ndarray)):
        return False
    raw = np.asarray(solution, dtype=object)
    if raw.ndim != 1:
        return False
    selected = []
    for value in raw:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
            return False
        number = float(value)
        if not np.isfinite(number) or number != np.floor(number) or number < 0 or number >= len(adjacency):
            return False
        selected.append(int(number))
    reference = _reference(problem)
    if len(selected) != len(reference):
        return False
    chosen = np.zeros(len(adjacency), dtype=bool)
    chosen[selected] = True
    for i in range(len(adjacency)):
        for j in range(i, len(adjacency)):
            if adjacency[i, j] != 0 and not (chosen[i] or chosen[j]):
                return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
