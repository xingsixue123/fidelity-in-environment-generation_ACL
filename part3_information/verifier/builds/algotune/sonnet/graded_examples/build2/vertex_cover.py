import numpy as np


def _min_cover_size(adj):
    """Exact minimum vertex cover size = n - (maximum independent set) = n - (max clique of the complement graph)."""
    import networkx as nx
    n = adj.shape[0]
    loops = np.diag(adj).astype(bool)          # a vertex with a self loop must be in every cover
    cand = [i for i in range(n) if not loops[i]]
    G = nx.Graph()
    G.add_nodes_from(cand)
    sub = adj[np.ix_(cand, cand)] if cand else np.zeros((0, 0), dtype=bool)
    m = len(cand)
    ii, jj = np.nonzero(~sub)
    for a, b in zip(ii.tolist(), jj.tolist()):
        if a < b:
            G.add_edge(cand[a], cand[b])
    if m == 0:
        alpha = 0
    else:
        clique, _ = nx.max_weight_clique(G, weight=None)
        alpha = len(clique)
    return n - alpha


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        adj = (A != 0)
        adj = adj | adj.T

        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        if isinstance(solution, np.ndarray):
            if solution.ndim != 1 or (solution.size and solution.dtype.kind not in "iu"):
                return False
            idx = [int(v) for v in solution.tolist()]
        elif isinstance(solution, (list, tuple, set, frozenset)):
            idx = []
            for v in solution:
                if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                    return False
                idx.append(int(v))
        else:
            return False

        if len(set(idx)) != len(idx):
            return False
        if any(v < 0 or v >= n for v in idx):
            return False

        chosen = np.zeros(n, dtype=bool)
        chosen[idx] = True
        # every edge (including self loops) must have an endpoint in the set
        uncovered = adj & ~chosen[:, None] & ~chosen[None, :]
        if uncovered.any():
            return False

        # minimum size
        return bool(len(idx) == _min_cover_size(adj))
    except Exception:
        return False
