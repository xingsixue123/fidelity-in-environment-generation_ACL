"""Validator for kd_tree (k nearest neighbours of every query).

indices: (n_queries, k) integer array, distinct per row.  The neighbours must be a correct k-NN set: the sorted true
distances of the returned indices must equal the k smallest true distances (ties may be broken arbitrarily, differences
below float32-level tolerance 4e-6*(|q|^2 + max|p|^2) are accepted), in ascending order.  'distances' must be consistent
with the returned indices and ascending.  The reference (faiss IndexFlatL2) returns SQUARED L2 distances while the
description says "Euclidean distances"; both conventions are accepted (one convention for the whole answer).
Optional extra keys (boundary_*) are ignored."""
import numpy as np


def _num(x):
    a = np.asarray(x)
    if a.dtype.kind == 'O':
        a = np.array(x, dtype=np.float64)
    if a.dtype.kind not in 'iuf':
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem['points'], dtype=np.float64)
        Q = np.asarray(problem['queries'], dtype=np.float64)
        k = int(problem['k'])
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        N, dim = P.shape
        nq = Q.shape[0]
        k = min(k, N)
        if not isinstance(solution, dict) or 'indices' not in solution or 'distances' not in solution:
            return False
        I = _num(solution['indices'])
        Dr = _num(solution['distances'])
        if I is None or Dr is None:
            return False
        if I.shape != (nq, k) or Dr.shape != (nq, k):
            return False
        if I.dtype.kind == 'f':
            if not np.all(np.isfinite(I)) or np.any(I != np.round(I)):
                return False
        I = I.astype(np.int64)
        Dr = Dr.astype(np.float64)
        if not np.all(np.isfinite(Dr)) or np.any(Dr < 0):
            return False
        if nq == 0 or k == 0:
            return True
        if I.min() < 0 or I.max() >= N:
            return False
        Is = np.sort(I, axis=1)
        if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
            return False
        p2 = np.einsum('ij,ij->i', P, P)
        maxp2 = float(p2.max())
        q2 = np.einsum('ij,ij->i', Q, Q)
        tol = 4e-6 * (q2 + maxp2) + 1e-12            # per query
        # true k smallest squared distances
        true_k = np.empty((nq, k))
        step = max(1, int(2e7 // max(N, 1)))
        for s in range(0, nq, step):
            Qs = Q[s:s + step]
            d2 = q2[s:s + step, None] + p2[None, :] - 2.0 * (Qs @ P.T)
            np.maximum(d2, 0.0, out=d2)
            if k < N:
                part = np.partition(d2, k - 1, axis=1)[:, :k]
            else:
                part = d2
            true_k[s:s + step] = np.sort(part, axis=1)
        # exact squared distances of the returned neighbours
        d2_idx = np.empty((nq, k))
        step2 = max(1, int(4e6 // max(k * dim, 1)))
        for s in range(0, nq, step2):
            diff = P[I[s:s + step2]] - Q[s:s + step2, None, :]
            d2_idx[s:s + step2] = np.einsum('ijk,ijk->ij', diff, diff)
        t = tol[:, None]
        # ascending order of the returned neighbours
        if k > 1 and np.any(d2_idx[:, 1:] < d2_idx[:, :-1] - t):
            return False
        # they are a correct k-NN set
        if np.any(np.abs(d2_idx - true_k) > t):
            return False

        def consistent(rep_sq):
            if np.any(np.abs(rep_sq - d2_idx) > t):
                return False
            if k > 1 and np.any(rep_sq[:, 1:] < rep_sq[:, :-1] - t):
                return False
            return True

        if consistent(Dr):             # squared distances (faiss convention)
            return True
        if consistent(Dr * Dr):        # Euclidean distances
            return True
        return False
    except Exception:
        return False
