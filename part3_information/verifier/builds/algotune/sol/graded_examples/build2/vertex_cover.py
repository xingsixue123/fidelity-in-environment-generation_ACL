import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        n = len(problem)
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        vertices = list(solution)
        if any(not isinstance(v, (int, np.integer)) or isinstance(v, (bool, np.bool_)) or v < 0 or v >= n for v in vertices):
            return False
        selected = set(vertices)
        if len(selected) != len(vertices):
            return False
        edges = [(i, j) for i in range(n) for j in range(i + 1, n) if problem[i][j]]
        if any(i not in selected and j not in selected for i, j in edges):
            return False
        if not vertices:
            return True
        clauses = [[i + 1, j + 1] for i, j in edges]
        clauses.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=len(vertices) - 1,
                                      encoding=EncType.seqcounter).clauses)
        with Solver(name='Minicard', bootstrap_with=clauses) as solver:
            return not solver.solve()
    except Exception:
        return False
