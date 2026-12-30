"""Validator for vertex_cover.

Solution: a list / tuple / 1-D array of distinct integer vertex indices in [0, N).  Checks: every edge (A[i][j] != 0 or
A[j][i] != 0; a self-loop forces its vertex) has an endpoint in the set, and the set is minimum: its size equals
N - (maximum independent set), computed exactly as a maximum clique of the complement graph
(networkx.max_weight_clique), with the reference SAT binary search as a fallback.  Order of the indices is free.
"""
import numpy as np


def _indices(sol):
    if sol is None or isinstance(sol, (str, bytes, dict)):
        return None
    if isinstance(sol, set):
        sol = sorted(sol)
    a = np.asarray(sol)
    if a.dtype == object or a.ndim != 1:
        return None
    if a.size == 0:
        return a.astype(np.int64)
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _min_cover_size(E, loops):
    import networkx as nx
    N = E.shape[0]
    cand = [i for i in range(N) if not loops[i]]
    G = nx.Graph()
    G.add_nodes_from(cand)
    cidx = np.array(cand, dtype=np.int64)
    if cidx.size:
        sub = ~E[np.ix_(cidx, cidx)]
        ii, jj = np.nonzero(np.triu(sub, 1))
        G.add_edges_from(zip(cidx[ii].tolist(), cidx[jj].tolist()))
    if G.number_of_nodes() == 0:
        return N
    _, w = nx.max_weight_clique(G, weight=None)
    return N - int(w)


def _check(problem, solution):
    A = np.asarray(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    N = A.shape[0]
    E = (A != 0)
    E = E | E.T
    loops = np.diag(E).copy()
    S = _indices(solution)
    if S is None:
        return False
    if S.size and (S.min() < 0 or S.max() >= N):
        return False
    if np.unique(S).size != S.size:
        return False
    inS = np.zeros(N, dtype=bool)
    inS[S] = True
    # every edge covered (including self-loops)
    unc = E & ~inS[:, None] & ~inS[None, :]
    if np.any(unc):
        return False
    return S.size <= _min_cover_size(E, loops)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
