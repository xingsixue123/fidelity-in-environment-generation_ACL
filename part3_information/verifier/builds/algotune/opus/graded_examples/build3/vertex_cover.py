"""Validator for vertex_cover.

Accepted iff the answer is a collection of distinct integer vertex indices in [0, n) that covers every edge of the
graph and whose size is minimum: a SAT check (pysat, same encoding as the reference) proves that no vertex cover with
one vertex fewer exists.
"""
import numpy as np


def _cover_exists(adj, k):
    """Is there a vertex cover of size <= k ? (same CNF + sequential-counter encoding as the reference)"""
    from pysat.card import CardEnc, EncType
    from pysat.formula import CNF
    from pysat.solvers import Solver
    n = len(adj)
    if k < 0:
        return False
    cnf = CNF()
    for i in range(n):
        for j in range(i + 1, n):
            if adj[i][j] == 1:
                cnf.append([i + 1, j + 1])
    if k < n:
        atmost = CardEnc.atmost(lits=[i + 1 for i in range(n)], bound=k, encoding=EncType.seqcounter)
        cnf.extend(atmost.clauses)
    with Solver(name="Minicard") as solver:
        solver.append_formula(cnf)
        return bool(solver.solve())


def _check(problem, solution):
    adj = problem
    n = len(adj)
    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1 or (solution.size and solution.dtype.kind not in "iu"):
            return False
        sel = [int(v) for v in solution.tolist()]
    elif not isinstance(solution, (list, tuple)):
        return False
    else:
        sel = []
        for v in solution:
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return False
            sel.append(int(v))
    if len(set(sel)) != len(sel):
        return False
    if any(v < 0 or v >= n for v in sel):
        return False
    A = np.asarray(adj)
    if A.shape != (n, n):
        return False
    chosen = np.zeros(n, dtype=bool)
    chosen[sel] = True
    iu, ju = np.nonzero(np.triu(A == 1, 1))
    if np.any(~chosen[iu] & ~chosen[ju]):
        return False
    # minimality: no cover of size len(sel) - 1
    if len(sel) == 0:
        return True
    return not _cover_exists(adj, len(sel) - 1)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
