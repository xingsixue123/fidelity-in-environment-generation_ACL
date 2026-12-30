"""Validator for vertex_cover.

solution: list of distinct vertex indices in [0, n).  Every edge (A[i][j] == 1, i != j) must have an endpoint in the list, and the
list must have the minimum possible size: n - (maximum independent set), the latter computed exactly by a bitset branch-and-bound
maximum-clique search on the complement graph.
"""
import numpy as np


def _max_clique_size(adj, n):
    """Size of a maximum clique; adj[i] is an int bitmask of the neighbours of i."""
    best = [0]

    def expand(R, P):
        # greedy colouring of P gives an upper bound
        order = []
        colors = []
        Pc = P
        c = 0
        while Pc:
            c += 1
            Q = Pc
            while Q:
                v = (Q & -Q).bit_length() - 1
                Q &= ~(1 << v)
                Q &= ~adj[v]
                Pc &= ~(1 << v)
                order.append(v)
                colors.append(c)
        for idx in range(len(order) - 1, -1, -1):
            if R + colors[idx] <= best[0]:
                return
            v = order[idx]
            newP = P & adj[v]
            if newP:
                expand(R + 1, newP)
            elif R + 1 > best[0]:
                best[0] = R + 1
            P &= ~(1 << v)

    expand(0, (1 << n) - 1)
    return best[0]


def _check(problem, solution):
    A = np.asarray(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    E = (A != 0)
    np.fill_diagonal(E, False)
    E = E | E.T
    if isinstance(solution, (dict, str, bytes)) or solution is None:
        return False
    s = np.asarray(solution)
    if s.size == 0:
        s = s.reshape(-1).astype(np.int64)
    if s.ndim != 1 or s.dtype == object or s.dtype.kind in "USVcb":
        return False
    if s.dtype.kind == "f":
        if not np.all(np.isfinite(s)) or not np.all(s == np.round(s)):
            return False
    elif s.dtype.kind not in "iu":
        return False
    s = s.astype(np.int64)
    if s.size and (s.min() < 0 or s.max() >= n):
        return False
    if np.unique(s).shape[0] != s.shape[0]:
        return False
    inC = np.zeros(n, dtype=bool)
    inC[s] = True
    # every edge covered: no edge between two vertices outside the cover
    out = ~inC
    if np.any(E[np.ix_(out, out)]):
        return False
    # minimum size: n - alpha(G) = n - omega(complement(G))
    comp = ~E
    np.fill_diagonal(comp, False)
    adj = []
    for i in range(n):
        m = 0
        for j in np.nonzero(comp[i])[0].tolist():
            m |= 1 << j
        adj.append(m)
    alpha = _max_clique_size(adj, n) if n else 0
    return int(s.shape[0]) == n - alpha


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
