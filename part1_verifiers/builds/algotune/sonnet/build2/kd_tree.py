"""Validator for kd_tree (k nearest neighbours of every query).

indices: (n_queries, k) distinct valid point indices per row; the returned set must be a correct k-NN set (its worst
member is not farther than the true k-th nearest neighbour, up to float32-level noise, so ties / near ties may be
resolved either way), listed by non-decreasing distance.
distances: must be consistent with the returned indices, either as true Euclidean distances (as the description says)
or as squared Euclidean distances (what the reference faiss IndexFlatL2 actually returns); one convention for the
whole array.
"""
import numpy as np

_C = 2e-6   # noise level relative to (|q|^2 + |p|^2): float32 faiss shows ~3e-7


def _num_array(x, ndim):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USVc":
        raise ValueError
    a = a.astype(float)
    if a.ndim != ndim or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _check(problem, solution):
    P = _num_array(problem["points"], 2)
    Q = _num_array(problem["queries"], 2)
    k = int(problem["k"])
    nP, d = P.shape
    nQ = Q.shape[0]
    if Q.shape[1] != d or k < 1 or k > nP:
        return False
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False

    raw = solution["indices"]
    if isinstance(raw, (str, bytes, dict)) or raw is None:
        return False
    I = np.asarray(raw)
    if I.dtype == object or I.dtype.kind not in "iuf" or I.shape != (nQ, k):
        return False
    if I.dtype.kind == "f":
        if not np.all(np.isfinite(I)) or not np.all(I == np.round(I)):
            return False
    I = I.astype(np.int64)
    if I.min() < 0 or I.max() >= nP:
        return False
    R = _num_array(solution["distances"], 2)
    if R.shape != (nQ, k):
        return False
    Is = np.sort(I, axis=1)
    if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
        return False

    # exact squared distances to the returned neighbours
    Pn = np.einsum("ij,ij->i", P, P)
    Qn = np.einsum("ij,ij->i", Q, Q)
    diff = Q[:, None, :] - P[I]                       # (nQ, k, d)
    D2 = np.einsum("qkd,qkd->qk", diff, diff)
    tol = _C * (Qn[:, None] + Pn[I]) + 1e-12

    # sorted by distance
    if k > 1 and np.any(D2[:, 1:] < D2[:, :-1] - np.maximum(tol[:, 1:], tol[:, :-1])):
        return False

    # the returned set must contain nothing farther than the true k-th nearest neighbour
    mu = P.mean(axis=0)
    Pc = P - mu
    Qc = Q - mu
    Pcn = np.einsum("ij,ij->i", Pc, Pc)
    Qcn = np.einsum("ij,ij->i", Qc, Qc)
    kth = np.empty(nQ)
    step = max(1, int(2e7 // max(nP, 1)))
    for s in range(0, nQ, step):
        e = min(nQ, s + step)
        M = Qcn[s:e, None] + Pcn[None, :] - 2.0 * (Qc[s:e] @ Pc.T)
        np.maximum(M, 0.0, out=M)
        kth[s:e] = np.partition(M, k - 1, axis=1)[:, k - 1]
    worst = D2.max(axis=1)
    sel_tol = _C * (Qn + Pn[I].max(axis=1)) + 1e-12
    # kth was computed in the centred frame (accurate); allow a little float slack for it as well
    if np.any(worst > kth + sel_tol + 1e-12 * (1 + kth)):
        return False

    # reported distances: Euclidean or squared Euclidean (single convention for the whole array)
    if np.any(R < 0):
        return False
    ok_sq = np.all(np.abs(R - D2) <= tol + 1e-6 * D2)
    ok_eu = np.all(np.abs(R * R - D2) <= tol + 1e-6 * D2)
    return bool(ok_sq or ok_eu)


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
