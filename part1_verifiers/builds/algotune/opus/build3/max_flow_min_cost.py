"""Validator for the max_flow_min_cost task.

Accepted: an n x n array F of finite numbers (list of lists or numpy array; fractional flows allowed) such that
  * 0 <= F[i][j] <= capacity[i][j] (F[i][j] = 0 wherever capacity is 0, incl. the diagonal),
  * flow conservation holds at every node other than s and t,
  * F is a MAXIMUM s-t flow: no augmenting s-t path in the residual graph (BFS),
  * F has MINIMUM cost among maximum flows: the residual graph has no negative-cost cycle
    (Bellman-Ford with a virtual source, vectorised with numpy).
All comparisons use the absolute tolerance 1e-6 * max(1, max capacity); cycle costs use 1e-9 * max(1, max cost).
These optimality certificates are exact, so any optimal flow (ties allowed) is accepted.
"""
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind not in "biuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    cap = np.asarray(problem["capacity"], dtype=np.float64)
    cost = np.asarray(problem["cost"], dtype=np.float64)
    s = int(problem["s"])
    t = int(problem["t"])
    n = cap.shape[0]
    if cap.shape != (n, n) or cost.shape != (n, n):
        return False
    if s == t or not (0 <= s < n and 0 <= t < n):
        return False
    F = _real_array(solution)
    if F is None or F.shape != (n, n):
        return False
    maxcap = float(np.max(cap)) if cap.size else 0.0
    eps = 1e-6 * max(1.0, maxcap)

    has_edge = cap > 0
    # capacity constraints
    if np.any(np.abs(F[~has_edge]) > eps):
        return False
    if np.any(F < -eps) or np.any(F > cap + eps):
        return False
    # conservation
    net_out = F.sum(axis=1) - F.sum(axis=0)
    mask = np.ones(n, dtype=bool)
    mask[s] = False
    mask[t] = False
    if np.any(np.abs(net_out[mask]) > eps):
        return False

    # residual graph
    ei, ej = np.nonzero(has_edge)
    f = F[ei, ej]
    c = cap[ei, ej]
    w = cost[ei, ej]
    fwd = (c - f) > eps
    bwd = f > eps
    src = np.concatenate([ei[fwd], ej[bwd]])
    dst = np.concatenate([ej[fwd], ei[bwd]])
    wc = np.concatenate([w[fwd], -w[bwd]])

    # maximality: t must not be reachable from s in the residual graph
    if src.size:
        R = scipy.sparse.csr_matrix((np.ones(src.size), (src, dst)), shape=(n, n))
        reach = scipy.sparse.csgraph.breadth_first_order(R, s, directed=True, return_predecessors=False)
        if t in set(reach.tolist()):
            return False

    # minimum cost: no negative cycle in the residual graph (Bellman-Ford from a virtual source)
    if src.size:
        ctol = 1e-9 * max(1.0, float(np.max(np.abs(cost))))
        if _has_negative_cycle(n, src, dst, wc, ctol):
            return False
    return True


def _has_negative_cycle(n, src, dst, w, ctol):
    """Vectorised Bellman-Ford (all distances start at 0 = virtual source). A cycle in the predecessor graph is
    a negative cycle (updates are strict improvements); it is detected by pointer doubling and confirmed by
    summing its arc weights."""
    dist = np.zeros(n)
    pred_arc = np.full(n, -1, dtype=np.int64)
    steps = max(1, int(np.ceil(np.log2(max(n, 2)))) + 1)
    for _ in range(n + 2):
        cand = dist[src] + w
        better = np.nonzero(cand < dist[dst] - ctol)[0]
        if better.size == 0:
            return False
        order = better[np.lexsort((cand[better], dst[better]))]
        v = dst[order]
        first = np.ones(v.size, dtype=bool)
        first[1:] = v[1:] != v[:-1]
        arcs = order[first]
        dist[dst[arcs]] = cand[arcs]
        pred_arc[dst[arcs]] = arcs
        # predecessor graph p (node -> node), -1 = none; p^(2^steps) >= 0 means the chain enters a cycle
        p = np.where(pred_arc >= 0, src[np.maximum(pred_arc, 0)], -1)
        q = p.copy()
        for _ in range(steps):
            q = np.where(q >= 0, q[np.maximum(q, 0)], -1)
        on = np.nonzero(q >= 0)[0]
        if on.size:
            z = int(q[on[0]])
            total = 0.0
            node = z
            for _ in range(n + 1):
                a = int(pred_arc[node])
                total += float(w[a])
                node = int(src[a])
                if node == z:
                    break
            if node == z and total < -ctol:
                return True
    return True  # still improving after n + 2 rounds: a negative cycle exists
