import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _minimum_cover_size(n, edges):
    if not edges:
        return 0

    def formula(bound):
        cnf = CNF()
        for i, j in edges:
            cnf.append([i + 1, j + 1])
        cnf.extend(
            CardEnc.atmost(
                lits=list(range(1, n + 1)), bound=bound, encoding=EncType.seqcounter
            ).clauses
        )
        return cnf

    left, right = -1, n
    while right - left > 1:
        mid = (left + right) // 2
        with Solver(name="Minicard") as solver:
            solver.append_formula(formula(mid))
            sat = solver.solve()
        if sat:
            right = mid
        else:
            left = mid
    return right


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        edges = [(i, j) for i in range(n) for j in range(i + 1, n) if A[i, j] != 0]
        selected = np.asarray(solution)
        if selected.ndim != 1 or np.any(selected != np.round(selected)):
            return False
        selected = selected.astype(int)
        if len(np.unique(selected)) != len(selected) or np.any((selected < 0) | (selected >= n)):
            return False
        chosen = set(selected.tolist())
        if any(i not in chosen and j not in chosen for i, j in edges):
            return False
        optimum = _minimum_cover_size(n, edges)
        return len(selected) == optimum
    except Exception:
        return False
