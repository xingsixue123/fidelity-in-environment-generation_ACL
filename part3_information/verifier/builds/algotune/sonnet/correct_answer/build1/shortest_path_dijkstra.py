"""Validator for shortest_path_dijkstra.

The reference all-pairs distance matrix is recomputed (scipy Dijkstra on the CSR graph, edges treated as
undirected exactly like the benchmark's reference: directed=False).  The answer must be a dict whose
"distance_matrix" is an n x n array that equals it: unreachable pairs must be None (np.inf / float('inf') are also
accepted for "no path"), finite entries must match to a relative tolerance of 1e-9.  NaN, -inf, strings, wrong
shapes, finite-vs-infinite disagreements are rejected.
"""
import numpy as np


def _dense(dm, n):
    if isinstance(dm, np.ndarray):
        if dm.dtype.kind not in "biuf" or dm.shape != (n, n):
            raise ValueError("bad array")
        return dm.astype(float)
    if not isinstance(dm, (list, tuple)) or len(dm) != n:
        raise ValueError("bad rows")
    out = np.empty((n, n), dtype=float)
    for i, row in enumerate(dm):
        if isinstance(row, np.ndarray):
            row = row.tolist()
        if not isinstance(row, (list, tuple)) or len(row) != n:
            raise ValueError("bad row")
        for j, v in enumerate(row):
            if v is None:
                out[i, j] = np.inf
            elif isinstance(v, (bool, str, bytes)):
                raise ValueError("bad entry")
            else:
                out[i, j] = float(v)
    return out


def _is_solution(problem, solution):
    try:
        import scipy.sparse as sp
        from scipy.sparse.csgraph import shortest_path
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        shape = tuple(int(v) for v in problem["shape"])
        n = shape[0]
        if shape != (n, n):
            return False
        G = sp.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        ref = shortest_path(csgraph=G, method="D", directed=False)
        D = _dense(solution["distance_matrix"], n)
        if np.any(np.isnan(D)) or np.any(D == -np.inf):
            return False
        inf_ref = np.isinf(ref)
        inf_sol = np.isinf(D)
        if np.any(inf_ref != inf_sol):
            return False
        fin = ~inf_ref
        a, b = D[fin], ref[fin]
        return bool(np.all(np.abs(a - b) <= 1e-9 * np.maximum(1.0, np.abs(b))))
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
