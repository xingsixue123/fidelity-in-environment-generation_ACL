"""Validator for the minimum vertex cover task."""
import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _minimum_cover_size(A):
    n = A.shape[0]
    edge_list = [(i, j) for i in range(n) for j in range(i + 1, n) if A[i, j] != 0]
    if not edge_list:
        return 0

    def formula(bound):
        cnf = CNF()
        for i, j in edge_list:
            cnf.append([i + 1, j + 1])
        atmost = CardEnc.atmost(lits=list(range(1, n + 1)), bound=bound,
                                encoding=EncType.seqcounter)
        cnf.extend(atmost.clauses)
        return cnf

    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        cnf = formula(mid)
        with Solver(name="Minicard") as solver:
            solver.append_formula(cnf)
            sat = solver.solve()
        if sat:
            hi = mid
        else:
            lo = mid + 1
    return lo


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        cover = np.asarray(solution)
        if cover.ndim != 1:
            return False
        if not np.all(np.isfinite(cover)):
            return False
        if np.max(np.abs(cover - np.round(cover))) > 1e-9:
            return False
        cover = cover.astype(np.int64)
        if np.any(cover < 0) or np.any(cover >= n):
            return False
        if len(np.unique(cover)) != len(cover):
            return False

        selected = set(int(v) for v in cover)
        for i in range(n):
            for j in range(i + 1, n):
                if A[i, j] != 0 and i not in selected and j not in selected:
                    return False

        optimum = _minimum_cover_size(A)
        if optimum is None:
            return False
        return len(selected) == optimum
    except Exception:
        return False
