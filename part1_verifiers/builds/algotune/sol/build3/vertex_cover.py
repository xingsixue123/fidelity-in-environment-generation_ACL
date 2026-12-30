import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        n = len(A)
        out = np.asarray(solution)
        if out.ndim != 1 or out.dtype.kind not in 'iu' or np.any(out < 0) or np.any(out >= n) or len(set(out.tolist())) != len(out):
            return False
        covered = np.zeros(n, dtype=bool)
        covered[out] = True
        u, v = np.where(np.triu(A, 1) != 0)
        if np.any(~(covered[u] | covered[v])):
            return False
        if len(out) == 0:
            return True
        clauses = [[int(i)+1, int(j)+1] for i,j in zip(u,v)]
        card = CardEnc.atmost(lits=list(range(1,n+1)), bound=len(out)-1, encoding=EncType.seqcounter)
        with Solver(name='Minicard') as solver:
            solver.append_formula(clauses)
            solver.append_formula(card.clauses)
            return not solver.solve()
    except Exception:
        return False
