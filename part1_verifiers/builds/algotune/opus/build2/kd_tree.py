"""Validator for the kd_tree task (exact k-nearest-neighbour search).

Solution: {"indices": (n_queries x k) ints, "distances": (n_queries x k) numbers}.
Accepted iff for every query
  * the k indices are distinct, valid point indices,
  * they are the k nearest points: the largest true distance among them is <= the true k-th smallest
    distance (+ a tolerance that covers float32 rounding, so near-ties may be broken either way),
  * they are listed in ascending order of true distance (same tolerance), and
  * the reported distances match the true distances of the reported indices.  The description asks for
    Euclidean distances, but the reference (faiss IndexFlatL2) returns SQUARED Euclidean distances;
    either convention is accepted, but it must be used consistently for the whole answer.
True distances are computed in float64 by brute force.
"""
import numbers

import numpy as np

SQ_ABS_RTOL = 1e-5      # squared-distance tolerance relative to (||q||^2 + max ||p||^2) (float32 noise)
SQ_RTOL = 1e-5          # plus relative to the distance itself


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    Q = np.asarray(problem["queries"], dtype=np.float64)
    k = int(problem["k"])
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
        return False
    N, nq = P.shape[0], Q.shape[0]
    k = min(k, N)
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False
    I = _real_array(solution["indices"])
    Dr = _real_array(solution["distances"])
    if I is None or Dr is None:
        return False
    if nq == 0 or k == 0:
        return I.size == 0 and Dr.size == 0
    if I.shape != (nq, k) or Dr.shape != (nq, k):
        return False
    If = I.astype(np.float64)
    if not np.all(np.isfinite(If)) or np.any(If != np.round(If)):
        return False
    I = If.astype(np.int64)
    if np.any(I < 0) or np.any(I >= N):
        return False
    Dr = Dr.astype(np.float64)
    if not np.all(np.isfinite(Dr)):
        return False
    Is = np.sort(I, axis=1)
    if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
        return False                                  # duplicate neighbours

    pn = np.einsum("ij,ij->i", P, P)
    qn = np.einsum("ij,ij->i", Q, Q)
    pmax = float(pn.max()) if N else 0.0

    # exact squared distances of the returned neighbours (chunked to bound memory)
    dim = P.shape[1]
    dret = np.empty((nq, k))
    chunk = max(1, int(1e7 // max(k * dim, 1)))
    for s in range(0, nq, chunk):
        e = min(nq, s + chunk)
        diff = Q[s:e, None, :] - P[I[s:e]]            # (chunk, k, dim)
        dret[s:e] = np.einsum("ijk,ijk->ij", diff, diff)
    tol = SQ_ABS_RTOL * (qn + pmax)[:, None] + SQ_RTOL * dret

    # true k-th smallest squared distance per query (chunked brute force, float64)
    kth = np.empty(nq)
    chunk = max(1, int(2e7 // max(N, 1)))
    for s in range(0, nq, chunk):
        e = min(nq, s + chunk)
        D = qn[s:e, None] + pn[None, :] - 2.0 * (Q[s:e] @ P.T)
        kth[s:e] = np.partition(D, k - 1, axis=1)[:, k - 1]
    # the expansion formula has rounding error ~1e-15*(|q|^2+|p|^2); covered by tol
    if np.any(dret.max(axis=1) > kth + tol.max(axis=1)):
        return False

    # ascending order (by true distance)
    if k > 1 and np.any(dret[:, :-1] > dret[:, 1:] + np.maximum(tol[:, :-1], tol[:, 1:])):
        return False

    # reported distances: squared (faiss/reference) or Euclidean, consistently
    ok_sq = np.all(np.abs(Dr - dret) <= tol)
    if ok_sq:
        return True
    if np.any(Dr < 0):
        return False
    ok_eu = np.all(np.abs(Dr * Dr - dret) <= tol)
    return bool(ok_eu)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
