import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _optimal_size(A):
    n = len(A)

    def cnf_for(k):
        cnf = CNF()
        for i in range(n):
            for j in range(i + 1, n):
                if A[i][j] == 1:
                    cnf.append([i + 1, j + 1])
        cnf.extend(CardEnc.atmost(lits=[i + 1 for i in range(n)], bound=k, encoding=EncType.seqcounter).clauses)
        return cnf

    # Exponential-free binary search over the cover size.
    lo, hi = 0, n
    best = n
    while lo <= hi:
        mid = (lo + hi) // 2
        with Solver(name='Minicard') as solver:
            solver.append_formula(cnf_for(mid))
            sat = solver.solve()
        if sat:
            best = mid
            hi = mid - 1
        else:
            lo = mid + 1
    return best


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        raw = np.asarray(solution)
        if raw.ndim != 1:
            return False
        if not np.all(np.isfinite(raw.astype(float))):
            return False
        vals = raw.astype(float)
        if not np.allclose(vals, np.round(vals), atol=1e-9):
            return False
        cover = [int(v) for v in np.round(vals).tolist()]
        if len(set(cover)) != len(cover):
            return False
        if any(v < 0 or v >= n for v in cover):
            return False
        S = set(cover)
        for i in range(n):
            for j in range(i + 1, n):
                if A[i][j] == 1 and i not in S and j not in S:
                    return False

        opt = _optimal_size(A)
        return len(cover) <= opt
    except Exception:
        return False
