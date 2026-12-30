"""Validator for the vertex_cover task (numpy; pysat only as a fallback).

solution: list of node indices (integral floats accepted, compared by value).  Every edge must have an endpoint in the
list (membership test) and the list length - repeats are NOT removed - must equal the minimum vertex cover size.
The minimum size is computed exactly as n - (maximum independent set) with a bitset branch-and-bound maximum-clique
search on the complement graph (colouring bound); if that search exceeds its node budget the SAT-based reference of
the task (Minicard + binary search) is used instead.  If every method fails the trivial reference (all vertices)
is used.
"""
import sys
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


class _Budget(Exception):
    pass


def _min_cover_size_bitset(E, node_budget=3_000_000):
    """E: boolean symmetric adjacency (no loops).  Returns the minimum vertex cover size."""
    n = E.shape[0]
    adj = [0] * n  # adjacency of the COMPLEMENT graph (clique search == independent set search)
    for i in range(n):
        m = 0
        for j in np.nonzero(~E[i])[0].tolist():
            if j != i:
                m |= 1 << j
        adj[i] = m
    best = [0]
    nodes = [0]
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old, n + 200))

    def color_sort(P):
        order = []
        colors = []
        color = 0
        Q = P
        while Q:
            color += 1
            R = Q
            while R:
                low = R & -R
                v = low.bit_length() - 1
                R &= ~low
                R &= ~adj[v]
                Q &= ~low
                order.append(v)
                colors.append(color)
        return order, colors

    def expand(P, size):
        nodes[0] += 1
        if nodes[0] > node_budget:
            raise _Budget()
        order, colors = color_sort(P)
        for i in range(len(order) - 1, -1, -1):
            if size + colors[i] <= best[0]:
                return
            v = order[i]
            newP = P & adj[v]
            if newP:
                expand(newP, size + 1)
            elif size + 1 > best[0]:
                best[0] = size + 1
            P &= ~(1 << v)

    try:
        if n:
            expand((1 << n) - 1, 0)
    finally:
        sys.setrecursionlimit(old)
    return n - best[0]


def _min_cover_size_sat(E):
    """The task's own reference: Minicard + binary search.  Returns size or None."""
    from pysat.card import CardEnc, EncType
    from pysat.formula import CNF
    from pysat.solvers import Solver
    n = E.shape[0]
    iu, ju = np.nonzero(np.triu(E, 1))

    def build(k):
        cnf = CNF()
        for i, j in zip(iu.tolist(), ju.tolist()):
            cnf.append([i + 1, j + 1])
        cnf.extend(CardEnc.atmost(lits=[i + 1 for i in range(n)], bound=k, encoding=EncType.seqcounter).clauses)
        return cnf

    with Solver(name='Minicard') as s:
        s.append_formula(build(0))
        if s.solve():
            return 0
    left, right = 0, n
    while right > left:
        if right == left + 1:
            return right
        mid = (left + right) // 2
        with Solver(name='Minicard') as s:
            s.append_formula(build(mid))
            if s.solve():
                model = s.get_model()
                right = sum(1 for i in range(n) if model[i] > 0)
            else:
                left = mid
    return right


def _min_cover_size(E):
    try:
        return _min_cover_size_bitset(E)
    except _Budget:
        pass
    except Exception:
        pass
    try:
        return _min_cover_size_sat(E)
    except Exception:
        return E.shape[0]  # trivial reference: all vertices


def _nodes(x, n):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.dtype.kind in 'iu':
        v = a.astype(np.int64)
    elif a.dtype.kind == 'f':
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        v = a.astype(np.int64)
    else:
        return None
    if len(v) and (v.min() < 0 or v.max() >= n):
        return None
    return v


def _check(problem, solution):
    A = np.array(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or A.dtype.kind not in 'biuf':
        return False
    n = A.shape[0]
    E = (A != 0)
    E = E | E.T
    np.fill_diagonal(E, False)
    v = _nodes(solution, n)
    if v is None:
        return False
    covered = np.zeros(n, dtype=bool)
    covered[v] = True
    unc = ~covered
    if np.any(E[np.ix_(unc, unc)]):
        return False
    return len(v) == _min_cover_size(E)


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
