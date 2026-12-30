"""Validator for kd_tree (exact k nearest neighbours).

Accept iff "indices" and "distances" are (n_queries x k) with k = min(problem k, n_points),
indices are valid, distinct per query, and form an exact k-NN set (every returned point is at most
as far as the true k-th nearest distance, up to float32-level tolerance), and distances are sorted
ascending and equal the true distances of the returned points. Both conventions are accepted
consistently for the whole answer: squared L2 distances (what the reference / faiss returns) or
plain Euclidean distances (what the description says). Tolerance: rel 1e-5 plus an absolute term of
5e-6 * (|q|^2 + |p|^2) (10x the float32 cancellation error of faiss).
"""
import numpy as np

_RTOL = 1e-5
_ATOL_REL = 5e-6


def _numeric_array(obj, kinds="iuf"):
    try:
        if obj is None or isinstance(obj, (str, bytes, dict)):
            return None
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.dtype.kind not in kinds:
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=float)
        Q = np.asarray(problem["queries"], dtype=float)
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        npnt, nq = P.shape[0], Q.shape[0]
        k = min(int(problem["k"]), npnt)
        if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
            return False
        I = _numeric_array(solution["indices"])
        D = _numeric_array(solution["distances"])
        if I is None or D is None:
            return False
        if I.shape != (nq, k) or D.shape != (nq, k):
            return False
        if nq == 0 or k == 0:
            return True
        if I.dtype.kind == "f":
            if not np.all(np.isfinite(I)) or np.any(I != np.round(I)):
                return False
        I = I.astype(np.int64)
        D = D.astype(float)
        if not np.all(np.isfinite(D)):
            return False
        if np.any(I < 0) or np.any(I >= npnt):
            return False
        Is = np.sort(I, axis=1)
        if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
            return False

        pn = np.einsum("ij,ij->i", P, P)
        qn = np.einsum("ij,ij->i", Q, Q)
        # true squared distances of the returned points (direct, accurate)
        diff = P[I] - Q[:, None, :]
        d2 = np.einsum("ijk,ijk->ij", diff, diff)
        atol2 = _ATOL_REL * (qn[:, None] + pn[I]) + 1e-12

        ok_sq = np.all(np.abs(D - d2) <= _RTOL * d2 + atol2)
        if not ok_sq:
            d1 = np.sqrt(d2)
            # tolerance of sqrt: |sqrt(a)-sqrt(b)| <= |a-b|/(sqrt(a)+sqrt(b))
            atol1 = atol2 / np.maximum(d1, np.sqrt(atol2))
            ok_eu = np.all(np.abs(D - d1) <= _RTOL * d1 + atol1)
            if not ok_eu:
                return False
            Dsq = None
            tol_sort = atol1
        else:
            tol_sort = atol2
        # sorted ascending (up to tolerance)
        if k > 1 and np.any(D[:, 1:] < D[:, :-1] - np.maximum(tol_sort[:, 1:], tol_sort[:, :-1]) - _RTOL * np.abs(D[:, :-1])):
            return False

        # exactness: k-th smallest true squared distance per query
        chunk = max(1, int(2e7 // max(1, npnt)))
        for s in range(0, nq, chunk):
            e = min(nq, s + chunk)
            G = qn[s:e, None] + pn[None, :] - 2.0 * (Q[s:e] @ P.T)
            kth = np.partition(G, k - 1, axis=1)[:, k - 1]
            tol = _ATOL_REL * (qn[s:e] + float(np.max(pn))) + 1e-12
            if np.any(d2[s:e] > kth[:, None] + _RTOL * np.abs(kth[:, None]) + tol[:, None]):
                return False
        return True
    except Exception:
        return False
