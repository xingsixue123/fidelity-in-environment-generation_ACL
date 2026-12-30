"""Validator for minimum_spanning_tree.

The answer's edges must be real edges of the input graph (with their input weight), acyclic, and span every connected
component (a spanning tree if the graph is connected, a spanning forest otherwise - this is what the reference
networkx routine returns); their total weight must equal the MST weight (ties between equal-weight trees are fine).
The order of the edges and the orientation (u, v) / (v, u) of each edge are not checked (the description's own example
is not sorted by (u, v))."""
import math
import numpy as np


def _int_vec(x, n):
    a = np.asarray(x)
    if a.dtype.kind == 'b' or a.dtype.kind not in 'iuf':
        return None
    if a.dtype.kind == 'f':
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
    a = a.astype(np.int64)
    if a.size and (a.min() < 0 or a.max() >= n):
        return None
    return a


def _find(p, a):
    while p[a] != a:
        p[a] = p[p[a]]
        a = p[a]
    return a


def is_solution(problem, solution) -> bool:
    try:
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        n = int(problem['num_nodes'])
        E = np.asarray(problem['edges'], dtype=np.float64).reshape(-1, 3)
        if not isinstance(solution, dict) or 'mst_edges' not in solution:
            return False
        sol = solution['mst_edges']
        if isinstance(sol, (str, bytes, dict)) or sol is None:
            return False
        sol_list = list(sol)
        m_sol = len(sol_list)
        # input graph without self loops
        U = E[:, 0].astype(np.int64)
        V = E[:, 1].astype(np.int64)
        W = E[:, 2]
        keep = U != V
        U, V, W = U[keep], V[keep], W[keep]
        a = np.minimum(U, V)
        b = np.maximum(U, V)
        # number of components -> expected number of tree edges
        if len(U):
            g = coo_matrix((np.ones(len(U)), (U, V)), shape=(n, n))
            c = connected_components(g, directed=False)[0]
        else:
            c = n
        n_expected = n - c
        if m_sol != n_expected:
            return False
        # reference MST weight: Kruskal on the sorted edges (stops after n - c edges)
        order = np.argsort(W, kind='stable')
        par = list(range(n))
        cnt = 0
        ref_total = []
        for u, v, w in zip(a[order].tolist(), b[order].tolist(), W[order].tolist()):
            ru, rv = _find(par, u), _find(par, v)
            if ru != rv:
                par[ru] = rv
                ref_total.append(w)
                cnt += 1
                if cnt == n_expected:
                    break
        ref_total = math.fsum(ref_total)
        if m_sol == 0:
            return True
        # solution edges
        try:
            S = np.array([list(e) for e in sol_list], dtype=np.float64)
        except Exception:
            return False
        if S.ndim != 2 or S.shape[1] != 3 or not np.all(np.isfinite(S)):
            return False
        su = _int_vec(S[:, 0], n)
        sv = _int_vec(S[:, 1], n)
        if su is None or sv is None or np.any(su == sv):
            return False
        sw = S[:, 2]
        sa = np.minimum(su, sv)
        sb = np.maximum(su, sv)
        skey = sa * n + sb
        if len(np.unique(skey)) != m_sol:          # duplicated edge
            return False
        ikey = a * n + b
        iorder = np.argsort(ikey, kind='stable')
        ikey_s = ikey[iorder]
        iw_s = W[iorder]
        lo = np.searchsorted(ikey_s, skey, side='left')
        hi = np.searchsorted(ikey_s, skey, side='right')
        if np.any(hi <= lo):                      # not an edge of the graph
            return False
        total = []
        par2 = list(range(n))
        for i in range(m_sol):
            cand = iw_s[lo[i]:hi[i]]
            close = np.isclose(cand, sw[i], rtol=1e-9, atol=1e-12)
            if not close.any():                   # reported weight is not the weight of that edge
                return False
            total.append(float(cand[close][0]))
            ru, rv = _find(par2, int(sa[i])), _find(par2, int(sb[i]))
            if ru == rv:                          # cycle
                return False
            par2[ru] = rv
        return math.fsum(total) <= ref_total + 1e-9 * max(1.0, abs(ref_total))
    except Exception:
        return False
