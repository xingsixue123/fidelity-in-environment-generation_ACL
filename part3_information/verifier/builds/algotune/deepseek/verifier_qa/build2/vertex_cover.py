"""Validator for the minimum vertex cover task."""
import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _mis_to_sat(adj_matrix, k):
    n = len(adj_matrix)
    cnf = CNF()
    for i in range(n):
        for j in range(i + 1, n):
            if adj_matrix[i][j] == 1:
                cnf.append([i + 1, j + 1])
    atmost_k = CardEnc.atmost(lits=[i + 1 for i in range(n)], bound=k,
                             encoding=EncType.seqcounter)
    cnf.extend(atmost_k.clauses)
    return cnf


def _reference(problem):
    try:
        n = len(problem)
        cnf = _mis_to_sat(problem, 0)
        with Solver(name='Minicard') as solver:
            solver.append_formula(cnf)
            sat = solver.solve()
            model = solver.get_model() if sat else None
            if model:
                return [i for i in range(len(problem)) if model[i] > 0]
        left = 0
        selected = list(range(n))
        right = n
        while right > left:
            if right == left + 1:
                return selected
            mid = (right + left) // 2
            cnf = _mis_to_sat(problem, mid)
            with Solver(name='Minicard') as solver:
                solver.append_formula(cnf)
                sat = solver.solve()
                model = solver.get_model() if sat else None
                if model:
                    selected = [i for i in range(len(problem)) if model[i] > 0]
                    right = len(selected)
                else:
                    left = mid
        return selected
    except Exception:
        return list(range(len(problem)))


def is_solution(problem, solution) -> bool:
    try:
        adj = np.asarray(problem, dtype=float)
        if adj.ndim != 2 or adj.shape[0] != adj.shape[1]:
            return False
        if not np.all(np.isfinite(adj)):
            return False
        n = adj.shape[0]
        if not _is_seq(solution):
            return False
        raw = list(solution)
        nodes = []
        for v in raw:
            if isinstance(v, (bool, np.bool_)):
                return False
            if not isinstance(v, (int, float, np.integer, np.floating)):
                return False
            try:
                fv = float(v)
            except Exception:
                return False
            if not np.isfinite(fv):
                return False
            iv = int(round(fv))
            if abs(fv - iv) > 1e-9:
                return False
            if iv < 0 or iv >= n:
                return False
            nodes.append(iv)
        ref = _reference(adj)
        if len(nodes) != len(ref):
            return False
        chosen = set(nodes)
        for i in range(n):
            for j in range(i + 1, n):
                if adj[i, j] != 0.0 and i not in chosen and j not in chosen:
                    return False
        return True
    except Exception:
        return False
