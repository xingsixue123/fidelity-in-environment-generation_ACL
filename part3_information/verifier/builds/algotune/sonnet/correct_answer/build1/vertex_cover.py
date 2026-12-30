"""Validator for vertex_cover.

solution = list of distinct vertex indices.  Accepted iff
  * every index is an integer in [0, n) (integral floats allowed, booleans / strings rejected) and no index is repeated,
  * every edge (A[i][j] == 1 or A[j][i] == 1) has an endpoint in the set (a self loop needs its own vertex),
  * the set has minimum cardinality: n - |set| equals the maximum independent set size of the graph, proven with
    an exact branch-and-bound maximum-clique search on the complement graph (bitsets + greedy colouring bounds).
"""
import sys
import numpy as np


def _as_index_list(sol, n):
    if isinstance(sol, np.ndarray):
        if sol.ndim != 1:
            raise ValueError("bad shape")
        sol = sol.tolist()
    if not isinstance(sol, (list, tuple)):
        raise ValueError("not a list")
    out = []
    for v in sol:
        if isinstance(v, (bool, np.bool_, str, bytes)) or v is None:
            raise ValueError("bad index")
        if isinstance(v, (float, np.floating)):
            if not np.isfinite(v) or float(v) != int(v):
                raise ValueError("bad index")
        elif not isinstance(v, (int, np.integer)):
            raise ValueError("bad index")
        v = int(v)
        if v < 0 or v >= n:
            raise ValueError("out of range")
        out.append(v)
    if len(set(out)) != len(out):
        raise ValueError("duplicates")
    return out


def _exists_independent_set_larger_than(comp, cand_mask, lower):
    """Is there a clique of size > lower in the graph given by bitset adjacency `comp` (restricted to cand_mask)?"""
    best = [lower]
    found = [False]

    def color_sort(P):
        order = []
        colors = []
        k = 0
        Q = P
        while Q:
            k += 1
            R = Q
            while R:
                low = R & -R
                v = low.bit_length() - 1
                R &= ~low
                R &= ~comp[v]
                Q &= ~low
                order.append(v)
                colors.append(k)
        return order, colors

    def expand(P, size):
        order, colors = color_sort(P)
        for idx in range(len(order) - 1, -1, -1):
            if size + colors[idx] <= best[0]:
                return
            v = order[idx]
            newP = P & comp[v]
            if newP:
                expand(newP, size + 1)
                if found[0]:
                    return
            elif size + 1 > best[0]:
                best[0] = size + 1
                found[0] = True
                return
            P &= ~(1 << v)

    if cand_mask:
        expand(cand_mask, 0)
    return found[0]


def _is_solution(problem, solution):
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.dtype.kind not in "biuf":
            return False
        n = A.shape[0]
        cover = _as_index_list(solution, n)
        adj = (A != 0)
        adj = adj | adj.T
        in_c = np.zeros(n, dtype=bool)
        in_c[cover] = True
        # every edge covered (also self loops)
        unc = adj & ~in_c[:, None] & ~in_c[None, :]
        if unc.any():
            return False
        k = len(cover)
        if k == 0:
            return True
        # optimality: no independent set of size >= n-k+1  <=>  no clique of that size in the complement graph
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(max(old, 10000))
        try:
            loops = np.diag(adj).copy()
            compl = ~adj
            np.fill_diagonal(compl, False)
            comp = []
            for i in range(n):
                idx = np.nonzero(compl[i])[0]
                m = 0
                for j in idx.tolist():
                    m |= 1 << j
                comp.append(m)
            cand = 0
            for i in range(n):
                if not loops[i]:
                    cand |= 1 << i
            # vertices with self loops can never be in an independent set -> remove them from all neighbourhoods
            if loops.any():
                comp = [m & cand for m in comp]
            better = _exists_independent_set_larger_than(comp, cand, n - k)
        finally:
            sys.setrecursionlimit(old)
        return not better
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
