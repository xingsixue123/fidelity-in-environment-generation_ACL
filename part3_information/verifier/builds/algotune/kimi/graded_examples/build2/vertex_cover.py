import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        selected = []
        for value in solution:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                return False
            selected.append(int(value))
        size = len(adjacency)
        if len(set(selected)) != len(selected) or any(value < 0 or value >= size for value in selected):
            return False
        chosen = np.zeros(size, dtype=bool)
        chosen[selected] = True
        for first in range(size):
            for second in range(first, size):
                if adjacency[first, second] != 0 and not (chosen[first] or chosen[second]):
                    return False
        if not selected:
            return True
        edges = [(first, second) for first in range(size) for second in range(first, size) if adjacency[first, second] != 0]

        def feasible(bound):
            formula = CNF()
            for first, second in edges:
                formula.append([first + 1, second + 1])
            formula.extend(CardEnc.atmost(lits=list(range(1, size + 1)), bound=bound, encoding=EncType.seqcounter).clauses)
            with Solver(name="Minicard") as solver:
                solver.append_formula(formula)
                return bool(solver.solve())

        return not feasible(len(selected) - 1)
    except BaseException:
        return False
