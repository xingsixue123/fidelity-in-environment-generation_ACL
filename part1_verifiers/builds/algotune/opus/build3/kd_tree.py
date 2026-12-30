"""Validator for the kd_tree task (exact k-nearest-neighbour search).

Accepted: {"indices": I, "distances": D} with I, D of shape (n_queries, k) where, for every query,
  * the k indices are distinct valid point indices that form a set of k nearest neighbours (Euclidean): sorted by
    exact (float64) squared distance, the i-th claimed neighbour is no farther than the true i-th nearest
    neighbour plus a float32-level tolerance (ties may be broken either way),
  * the neighbours are listed in ascending order of distance (same tolerance),
  * D holds the distances to those neighbours, either as Euclidean distances (as the description says) or as
    squared Euclidean distances (what the faiss-based reference returns); one convention for the whole answer.
Extra keys (e.g. boundary_* for the hypercube_shell variant) are ignored.
The tolerance is 1e-5 * (|q|^2 + max|p|^2) + 1e-12 on squared distances, which covers float32 (faiss) arithmetic.
"""
import numpy as np

REL = 1e-5            # tolerance on squared distances, relative to |q|^2 + max |p|^2
F32_EPS = float(np.finfo(np.float32).eps)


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
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _int_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    Q = np.asarray(problem["queries"], dtype=np.float64)
    k = int(problem["k"])
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
        return False
    N, d = P.shape
    M = Q.shape[0]
    k = min(k, N)
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False
    I = _int_array(solution["indices"])
    Dc = _real_array(solution["distances"])
    if I is None or Dc is None:
        return False
    if M == 0 or k == 0:
        return I.size == 0 and Dc.size == 0
    if I.shape != (M, k) or Dc.shape != (M, k):
        return False
    if I.min() < 0 or I.max() >= N:
        return False
    Is = np.sort(I, axis=1)
    if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
        return False
    if np.any(Dc < 0):
        return False

    # centre the data to reduce cancellation in |q|^2 + |p|^2 - 2 q.p
    c = P.mean(axis=0)
    Pc = P - c
    Qc = Q - c
    pn = np.einsum("ij,ij->i", Pc, Pc)
    qn = np.einsum("ij,ij->i", Qc, Qc)
    pmax = float(pn.max())
    # tolerance on squared distances (per query); based on the uncentred norms, which is what float32
    # implementations such as faiss work with
    qraw = np.einsum("ij,ij->i", Q, Q)
    praw = float(np.max(np.einsum("ij,ij->i", P, P)))
    tol = REL * (np.maximum(qraw, qn) + max(praw, pmax)) + 1e-12

    # exact squared distances of the claimed neighbours
    claimed = np.empty((M, k))
    B = max(1, int(2_000_000 // max(1, k * d)))
    for s in range(0, M, B):
        diff = Qc[s:s + B, None, :] - Pc[I[s:s + B]]
        claimed[s:s + B] = np.einsum("ijk,ijk->ij", diff, diff)

    # ascending order
    if k > 1 and np.any(claimed[:, 1:] < claimed[:, :-1] - tol[:, None]):
        return False
    # reported distances: Euclidean or squared, consistently
    ok_sq = np.all(np.abs(Dc - claimed) <= tol[:, None])
    ok_eu = np.all(np.abs(Dc * Dc - claimed) <= tol[:, None])
    if not (ok_sq or ok_eu):
        return False

    # Exactness of the neighbour set. With cs = claimed squared distances sorted ascending and e_j the true
    # j-th smallest squared distance, we need cs[j] <= e_j + tol for all j < k, i.e. for every j fewer than
    # j+1 points have squared distance < cs[j] - tol. Only points closer than thr = cs[k-1] - tol matter; they
    # are found by a float32 screening pass with a rigorous error margin and then re-evaluated exactly.
    cs = np.sort(claimed, axis=1)
    thr = cs[:, -1] - tol
    P32 = Pc.astype(np.float32)
    pn32 = pn.astype(np.float32)
    rows_per = max(1, int(8_000_000 // max(1, N)))
    for s in range(0, M, rows_per):
        q = Qc[s:s + rows_per]
        b = q.shape[0]
        G = q.astype(np.float32) @ P32.T
        approx = (qn[s:s + b, None].astype(np.float32) + pn32[None, :]) - 2.0 * G
        # error bound of the float32 evaluation (inputs rounded to float32, length-d dot product, 2 additions)
        err = (d + 8) * F32_EPS * (qn[s:s + b] + pmax + 2.0 * np.sqrt(qn[s:s + b] * pmax)) + 1e-30
        # early rejection: >= k points certainly closer than thr (approx + err < thr) -> wrong neighbours
        sure = np.count_nonzero(approx < (thr[s:s + b] - err)[:, None], axis=1)
        if np.any(sure >= k):
            return False
        rr, cc = np.nonzero(approx < (thr[s:s + b] + err)[:, None])
        if rr.size == 0:
            continue
        exact = np.empty(rr.size)
        step = max(1, int(2_000_000 // max(1, d)))
        for t in range(0, rr.size, step):
            diff = q[rr[t:t + step]] - Pc[cc[t:t + step]]
            exact[t:t + step] = np.einsum("ij,ij->i", diff, diff)
        keep = exact < thr[s + rr]
        rr = rr[keep]
        exact = exact[keep]
        if rr.size == 0:
            continue
        order = np.lexsort((exact, rr))
        rr = rr[order]
        exact = exact[order]
        starts = np.searchsorted(rr, np.arange(b))
        pos = np.arange(rr.shape[0]) - starts[rr]
        if np.any(pos >= k):
            return False
        if np.any(exact < cs[s + rr, pos] - tol[s + rr]):
            return False
    return True
