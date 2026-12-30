import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        graph = np.asarray(problem)
        n = len(graph)
        selected = np.asarray(solution)
        if selected.ndim != 1:
            return False
        if selected.dtype.kind not in 'iu':
            if selected.dtype.kind != 'O' or not all(isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_)) for v in selected.flat):
                return False
            selected = selected.astype(int)
        if np.any(selected < 0) or np.any(selected >= n) or len(np.unique(selected)) != len(selected):
            return False
        chosen = np.zeros(n, dtype=bool)
        chosen[selected] = True
        u, v = np.where(np.triu(graph, 1) != 0)
        if np.any(~(chosen[u] | chosen[v])):
            return False
        if len(selected) == 0:
            return True
        clauses = [[int(i) + 1, int(j) + 1] for i, j in zip(u, v)]
        clauses.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=len(selected) - 1,
                                      encoding=EncType.seqcounter).clauses)
        with Solver(name='Minicard', bootstrap_with=clauses) as solver:
            return not solver.solve()
    except BaseException:
        return False
