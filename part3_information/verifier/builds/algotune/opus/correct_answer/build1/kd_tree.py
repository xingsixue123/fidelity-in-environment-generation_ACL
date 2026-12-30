"""Validator for the kd_tree task (exact k nearest neighbours).

`indices` and `distances` must both have shape (n_queries, k) with k = min(problem k, n_points).
  * indices: integers in [0, n_points), distinct within a row;
  * the k returned points must be k nearest neighbours: after sorting, the j-th returned squared distance (exact,
    float64) may exceed the true j-th smallest squared distance by at most a slack that covers float32 evaluation
    (the reference uses faiss in float32):  slack_q = 2e-6 * (|q|^2 + max_p |p|^2) + 1e-12.  Ties may be broken
    arbitrarily;
  * rows must be ordered by increasing distance (up to the same slack);
  * `distances` may be given either as squared Euclidean distances (what the faiss-based reference returns) or as
    Euclidean distances (what the description says); one convention for the whole answer, each value within the
    slack (+1e-6 relative) of the exact value for the returned index.
Extra keys (e.g. boundary_* from the reference) are ignored.
"""
import numpy as np

SLACK_REL = 2e-6
VAL_RTOL = 1e-6


def _int_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    try:
        arr = np.asarray(x)
    except Exception:
        return None
    if arr.dtype == object:
        try:
            arr = np.asarray(x, dtype=np.float64)
        except Exception:
            return None
    if arr.shape != shape:
        if arr.size == 0 and shape[0] * shape[1] == 0:
            return np.zeros(shape, dtype=np.int64)
        return None
    if arr.dtype.kind in "iu":
        return arr.astype(np.int64)
    if arr.dtype.kind == "f":
        if not np.all(np.isfinite(arr)) or not np.all(arr == np.round(arr)):
            return None
        return arr.astype(np.int64)
    return None


def _float_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    try:
        arr = np.asarray(x)
        if arr.dtype == object or arr.dtype.kind not in "iuf":
            arr = np.asarray(x, dtype=np.float64)
        arr = np.asarray(arr, dtype=np.float64)
    except Exception:
        return None
    if arr.shape != shape:
        if arr.size == 0 and shape[0] * shape[1] == 0:
            return np.zeros(shape)
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    Q = np.asarray(problem["queries"], dtype=np.float64)
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
        return False
    N, dim = P.shape
    M = Q.shape[0]
    k = min(int(problem["k"]), N)
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False
    I = _int_matrix(solution["indices"], (M, k))
    Dv = _float_matrix(solution["distances"], (M, k))
    if I is None or Dv is None:
        return False
    if M == 0 or k == 0:
        return True
    if np.any(I < 0) or np.any(I >= N):
        return False
    if k > 1:
        srt = np.sort(I, axis=1)
        if np.any(srt[:, 1:] == srt[:, :-1]):
            return False

    p2 = np.einsum("ij,ij->i", P, P)
    q2 = np.einsum("ij,ij->i", Q, Q)
    slack = SLACK_REL * (q2 + float(np.max(p2))) + 1e-12  # per query

    # exact squared distances of the returned neighbours
    d2_ret = np.empty((M, k))
    for s in range(0, M, max(1, 2_000_000 // max(1, k * dim))):
        e = s + max(1, 2_000_000 // max(1, k * dim))
        diff = Q[s:e, None, :] - P[I[s:e]]
        d2_ret[s:e] = np.einsum("ijk,ijk->ij", diff, diff)

    # rows ordered by increasing distance
    if k > 1 and np.any(d2_ret[:, 1:] < d2_ret[:, :-1] - slack[:, None]):
        return False

    # reported distances: squared or Euclidean convention
    sq_ok = np.all(np.abs(Dv - d2_ret) <= slack[:, None] + VAL_RTOL * d2_ret)
    eu_ok = np.all(Dv >= 0) and np.all(np.abs(Dv * Dv - d2_ret) <= slack[:, None] + VAL_RTOL * d2_ret)
    if not (sq_ok or eu_ok):
        return False

    # true k smallest squared distances (float64 brute force, chunked)
    ret_sorted = np.sort(d2_ret, axis=1)
    chunk = max(1, int(4_000_000 // max(N, 1)))
    PT = np.ascontiguousarray(P.T)
    # Condition: for every j, ret_sorted[j] <= true_sorted[j] + slack.  Only points strictly closer than
    # ret_sorted[k-1] - slack can violate it; there may be at most k-1 of them per query.
    for s in range(0, M, chunk):
        e = min(M, s + chunk)
        D = q2[s:e, None] + p2[None, :] - 2.0 * (Q[s:e] @ PT)
        thr = ret_sorted[s:e, -1] - slack[s:e]
        C = D < thr[:, None]
        if np.any(C.sum(axis=1) > k - 1):
            return False
        rows, cols = np.nonzero(C)
        if rows.size:
            vals = D[rows, cols]
            order = np.lexsort((vals, rows))
            rows = rows[order]
            vals = vals[order]
            rank = np.arange(rows.size) - np.searchsorted(rows, rows, side="left")
            if np.any(ret_sorted[s + rows, rank] > vals + slack[s + rows]):
                return False
    return True
