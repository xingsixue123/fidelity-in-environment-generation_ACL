"""Validator for kd_tree (exact k-nearest-neighbour search).

Checks: "indices" and "distances" are (n_queries, k) arrays (k = min(problem k, n_points)); indices are valid,
distinct per row; every reported distance equals the true distance of the reported point, where the distances may
be given either all as squared L2 (what the faiss reference returns) or all as plain Euclidean L2 (what the
description says), tolerance rtol 1e-4 plus a float32-level absolute term; rows are sorted ascending; and the
returned set is an exact k-nearest set (its sorted true distances equal the k smallest true distances up to rtol
1e-5, so ties may be broken either way).  Extra keys are ignored.
"""
import numpy as np

_D_RTOL = 1e-4
_D_ATOL_REL = 1e-6   # times (|q|^2 + |p|^2): float32 level
_KNN_RTOL = 1e-5


def _int_matrix(x):
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x)
    if a.dtype == object:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _check(problem, solution):
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False
    P = np.asarray(problem["points"], dtype=float)
    Q = np.asarray(problem["queries"], dtype=float)
    if P.ndim != 2 or Q.ndim != 2:
        return False
    n_pts = P.shape[0]
    nq = Q.shape[0]
    k = min(int(problem["k"]), n_pts)

    I = _int_matrix(solution["indices"])
    if I is None:
        return False
    if nq == 0 or k == 0:
        return I.size == 0
    if I.shape != (nq, k):
        return False
    Draw = solution["distances"]
    if Draw is None or isinstance(Draw, (str, bytes, dict)):
        return False
    D = np.asarray(Draw)
    if D.dtype == object or D.dtype.kind not in "iuf":
        return False
    D = D.astype(float)
    if D.shape != (nq, k) or not np.all(np.isfinite(D)) or np.any(D < 0):
        return False
    if np.any(I < 0) or np.any(I >= n_pts):
        return False
    Is = np.sort(I, axis=1)
    if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
        return False

    pn = np.einsum("ij,ij->i", P, P)
    qn = np.einsum("ij,ij->i", Q, Q)

    # true squared distances of the reported neighbours (chunked to bound memory)
    T = np.empty((nq, k))
    step = max(1, int(1e7 // max(1, k * P.shape[1])))
    for s in range(0, nq, step):
        diff = P[I[s:s + step]] - Q[s:s + step, None, :]
        T[s:s + step] = np.einsum("ijk,ijk->ij", diff, diff)
    atol = _D_ATOL_REL * (qn[:, None] + pn[I]) + 1e-300
    sq_ok = np.all(np.abs(D - T) <= _D_RTOL * T + atol)
    eu_ok = np.all(np.abs(D * D - T) <= 2 * _D_RTOL * T + 2 * atol)
    if not (sq_ok or eu_ok):
        return False
    # ascending order of reported distances
    if k > 1:
        dd = np.diff(D, axis=1)
        if np.any(dd < -(_D_RTOL * np.abs(D[:, 1:]) + 1e-12)):
            return False

    # exact k-NN: compare with brute force (chunked)
    Ts = np.sort(T, axis=1)
    chunk = max(1, int(2e7 // max(1, n_pts)))
    for s in range(0, nq, chunk):
        Qc = Q[s:s + chunk]
        d2 = qn[s:s + chunk, None] + pn[None, :] - 2.0 * (Qc @ P.T)
        if k < n_pts:
            part = np.partition(d2, k - 1, axis=1)[:, :k]
        else:
            part = d2
        best = np.sort(part, axis=1)
        tol = _KNN_RTOL * np.abs(best) + 1e-12 * (qn[s:s + chunk, None] + pn.max())
        if np.any(Ts[s:s + chunk] > best + tol):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
