from numbers import Real

import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _covers(adjacency, selected):
    chosen = set(selected)
    n = len(adjacency)
    for i in range(n):
        for j in range(i, n):
            if adjacency[i][j] != 0 and i not in chosen and j not in chosen:
                return False
    return True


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
        n = len(adjacency)
        if type(solution) is not np.ndarray and not isinstance(solution, (list, tuple)):
            return False
        selected = []
        for value in solution:
            if not isinstance(value, Real) or not np.isfinite(value) or float(value) != int(value):
                return False
            index = int(value)
            if index < 0 or index >= n:
                return False
            selected.append(index)
        if not _covers(adjacency, selected):
            return False
        try:
            reference = _reference_cover(problem)
            if not _covers(adjacency, reference):
                reference = list(range(n))
        except Exception:
            reference = list(range(n))
        return bool(len(selected) == len(reference))
    except Exception:
        return False
