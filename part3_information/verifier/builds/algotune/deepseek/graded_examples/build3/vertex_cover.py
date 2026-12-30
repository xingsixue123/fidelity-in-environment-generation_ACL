import numpy as np


def _min_cover_size(A):
    n = A.shape[0]
    try:
        from pysat.card import CardEnc, EncType
        from pysat.formula import CNF
        from pysat.solvers import Solver
    except Exception:
        return None
    # Clauses [i+1, j+1] say at least one endpoint of every edge is selected,
    # i.e. the selected variables form a vertex cover.
    edge_clauses = []
    for i in range(n):
        for j in range(i + 1, n):
            if A[i, j] != 0:
                edge_clauses.append([i + 1, j + 1])

    def sat_with_atmost(bound):
        cnf = CNF()
        cnf.extend(edge_clauses)
        if bound < n:
            cnf.extend(CardEnc.atmost(lits=list(range(1, n + 1)), bound=bound,
                                      encoding=EncType.seqcounter).clauses)
        with Solver(name="Minicard") as solver:
            solver.append_formula(cnf)
            return bool(solver.solve())

    # Smallest vertex-cover size by binary search on the cardinality bound.
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        if sat_with_atmost(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        cover = []
        for v in np.asarray(solution).reshape(-1):
            if isinstance(v, (bool, np.bool_)):
                return False
            if int(v) != v:
                return False
            iv = int(v)
            if iv < 0 or iv >= n:
                return False
            cover.append(iv)
        if len(set(cover)) != len(cover):
            return False
        chosen = set(cover)

        edges = []
        for i in range(n):
            for j in range(i + 1, n):
                if A[i, j] != 0:
                    edges.append((i, j))
                    if i not in chosen and j not in chosen:
                        return False

        opt = _min_cover_size(A)
        if opt is None:
            return False
        return bool(len(cover) == opt)
    except Exception:
        return False
