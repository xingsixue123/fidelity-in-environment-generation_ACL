import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _as_node(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        f = float(value)
        if not np.isfinite(f) or not f.is_integer():
            return None
        return int(f)
    return None


def _min_cover_size(adj):
    n = len(adj)
    if n == 0:
        return 0
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if adj[i][j] == 1]
    if not edges:
        return 0

    def satisfiable(bound):
        cnf = CNF()
        for u, v in edges:
            cnf.append([u + 1, v + 1])
        atmost = CardEnc.atmost(
            lits=list(range(1, n + 1)), bound=bound, encoding=EncType.seqcounter
        )
        cnf.extend(atmost.clauses)
        with Solver(name='Minicard') as solver:
            solver.append_formula(cnf)
            return solver.solve()

    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        if satisfiable(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def is_solution(problem, solution) -> bool:
    try:
        adj = np.asarray(problem)
        if adj.ndim != 2 or adj.shape[0] != adj.shape[1]:
            return False
        n = adj.shape[0]

        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        nodes = []
        for value in solution:
            node = _as_node(value)
            if node is None or node < 0 or node >= n:
                return False
            nodes.append(node)

        # Do NOT de-duplicate: the length (counting repeats) must equal the
        # exact minimum cover size.
        try:
            min_size = _min_cover_size(adj)
        except Exception:
            min_size = n
        if len(nodes) != min_size:
            return False

        chosen = set(nodes)
        for i in range(n):
            for j in range(i + 1, n):
                if adj[i][j] == 1 and i not in chosen and j not in chosen:
                    return False
        return True
    except Exception:
        return False
