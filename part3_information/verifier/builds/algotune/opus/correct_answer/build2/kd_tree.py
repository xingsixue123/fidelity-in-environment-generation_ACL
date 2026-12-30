"""Validator for the kd_tree task (exact k-nearest-neighbour search, Euclidean metric).

For every query the submitted row of `indices` must hold k = min(k, n_points) distinct valid point indices whose
true distances, sorted, equal the true k smallest distances (ties may be broken arbitrarily), and the row must be
ordered by ascending distance. `distances` must be the distances of those indices. The description says
"Euclidean distances" while the reference (faiss IndexFlatL2) returns SQUARED Euclidean distances, so both
conventions are accepted, provided one convention is used consistently for the whole answer.

Tolerances are on squared distances and are relative to |q|^2 + max|p|^2, sized so that float32 brute force (what
the faiss reference does) passes while a genuinely wrong neighbour is rejected. Boundary keys that the reference
adds for the 'hypercube_shell' distribution (never generated) are ignored.
"""
import numbers

import numpy as np

try:
    import faiss
except Exception:  # pragma: no cover
    faiss = None

_REL_TOL = 1e-5      # tolerance on squared distances, relative to |q|^2 + max_j |p_j|^2
_EXTRA = 16          # extra candidates fetched in float32 before exact float64 refinement


def _as_real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def _as_index_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    if a.dtype.kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Integral):
                return None
        return a.astype(np.int64)
    return None


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _sqdist_rows(Q, P, I):
    """Exact float64 squared distances between Q[i] and P[I[i, j]]."""
    out = np.empty(I.shape, dtype=np.float64)
    step = max(1, 2_000_000 // max(1, I.shape[1] * P.shape[1]))
    for s in range(0, I.shape[0], step):
        diff = P[I[s:s + step]] - Q[s:s + step, None, :]
        out[s:s + step] = np.einsum("ijk,ijk->ij", diff, diff)
    return out


def _true_knn_sqdist(P, Q, k, tol):
    """Sorted true k smallest squared distances for every query (float64-exact up to rounding)."""
    nq, n = Q.shape[0], P.shape[0]
    m = min(n, k + _EXTRA)
    cand = None
    if faiss is not None and n > m:
        try:
            index = faiss.IndexFlatL2(P.shape[1])
            index.add(np.ascontiguousarray(P, dtype=np.float32))
            D32, cand = index.search(np.ascontiguousarray(Q, dtype=np.float32), m)
            if np.any(cand < 0):
                cand = None
        except Exception:
            cand = None
    result = np.empty((nq, k), dtype=np.float64)
    need_full = np.ones(nq, dtype=bool)
    if cand is not None:
        d2c = _sqdist_rows(Q, P, cand)
        d2c.sort(axis=1)
        result[:] = d2c[:, :k]
        # candidates are sufficient if the m-th float32 distance clearly exceeds the k-th one
        need_full = ~(D32[:, m - 1] > D32[:, k - 1] + 4.0 * tol)
    if np.any(need_full):
        rows = np.nonzero(need_full)[0]
        pn = np.einsum("ij,ij->i", P, P)
        step = max(1, 4_000_000 // max(1, n))
        for s in range(0, rows.size, step):
            r = rows[s:s + step]
            Qr = Q[r]
            d2 = np.einsum("ij,ij->i", Qr, Qr)[:, None] + pn[None, :] - 2.0 * (Qr @ P.T)
            if k < n:
                part = np.argpartition(d2, k - 1 + min(_EXTRA, n - k), axis=1)[:, :min(n, k + _EXTRA)]
            else:
                part = np.tile(np.arange(n), (r.size, 1))
            exact = _sqdist_rows(Qr, P, part)
            exact.sort(axis=1)
            result[r] = exact[:, :k]
    return result


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    Q = np.asarray(problem["queries"], dtype=np.float64)
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
        return False
    n, nq = P.shape[0], Q.shape[0]
    k = min(int(problem["k"]), n)
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False
    I = _as_index_array(solution["indices"])
    D = _as_real_array(solution["distances"])
    if I is None or D is None:
        return False
    if I.shape != (nq, k) or D.shape != (nq, k):
        if k == 0 and I.size == 0 and D.size == 0 and len(I) == nq and len(D) == nq:
            return True
        return False
    if nq == 0 or k == 0:
        return True
    if np.any(I < 0) or np.any(I >= n):
        return False
    Is = np.sort(I, axis=1)
    if np.any(Is[:, 1:] == Is[:, :-1]):
        return False                                    # repeated neighbour

    qn = np.einsum("ij,ij->i", Q, Q)
    tol = _REL_TOL * (qn + float(np.max(np.einsum("ij,ij->i", P, P))))   # per query, on squared distances
    tcol = tol[:, None]

    d2 = _sqdist_rows(Q, P, I)                          # true squared distances of the submitted neighbours
    # neighbours listed in ascending order of distance
    if np.any(d2[:, 1:] < d2[:, :-1] - tcol):
        return False
    # they are the k nearest: sorted true distances match the k smallest ones
    true_k = _true_knn_sqdist(P, Q, k, tol)
    if np.any(np.sort(d2, axis=1) > true_k + tcol):
        return False
    # reported distances: squared or plain Euclidean, consistently, in ascending order
    if np.any(D[:, 1:] < D[:, :-1] - tcol):
        return False
    squared_ok = bool(np.all(np.abs(D - d2) <= tcol))
    euclid_ok = bool(np.all(D >= 0) and np.all(np.abs(D * D - d2) <= tcol))
    return squared_ok or euclid_ok
