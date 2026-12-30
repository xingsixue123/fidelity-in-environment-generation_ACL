import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _parse_int_1d(obj):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.integer):
            return None
        return [int(x) for x in obj.tolist()]
    if isinstance(obj, (list, tuple)):
        out = []
        for item in obj:
            if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, np.integer)):
                return None
            out.append(int(item))
        return out
    return None


def _has_vertex_cover_at_most(A: np.ndarray, k: int) -> bool:
    n = A.shape[0]
    if k < 0:
        return False
    cnf = CNF()
    for i in range(n):
        if A[i, i] != 0:
            cnf.append([i + 1])
        for j in range(i + 1, n):
            if A[i, j] != 0 or A[j, i] != 0:
                cnf.append([i + 1, j + 1])
    if k < n:
        atmost_k = CardEnc.atmost(
            lits=[i + 1 for i in range(n)], bound=k, encoding=EncType.seqcounter
        )
        cnf.extend(atmost_k.clauses)
    with Solver(name="Minicard") as solver:
        solver.append_formula(cnf)
        return bool(solver.solve())


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        if A.dtype == np.bool_:
            A_num = A.astype(np.int64)
        elif np.issubdtype(A.dtype, np.number) and not np.issubdtype(A.dtype, np.complexfloating):
            A_num = A.astype(np.float64)
            if not np.all(np.isfinite(A_num)):
                return False
        else:
            return False
        n = A_num.shape[0]

        cover = _parse_int_1d(solution)
        if cover is None:
            return False

        # Valid distinct vertex indices in [0, n - 1]
        if any(v < 0 or v >= n for v in cover):
            return False
        if len(set(cover)) != len(cover):
            return False

        if n == 0:
            return bool(len(cover) == 0)

        # 1. Verify valid vertex cover: uncovered vertices must have no edges between them (nor self-loops)
        covered_mask = np.zeros(n, dtype=bool)
        if cover:
            covered_mask[cover] = True
        uncovered = np.flatnonzero(~covered_mask)
        if uncovered.size > 0:
            sub = A_num[np.ix_(uncovered, uncovered)]
            if np.any(sub != 0):
                return False

        # 2. Verify exact minimality: no vertex cover of size (len(cover) - 1) exists
        k = len(cover)
        if k == 0:
            return True
        if _has_vertex_cover_at_most(A_num, k - 1):
            return False

        return True
    except Exception:
        return False
