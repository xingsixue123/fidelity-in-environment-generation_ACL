import numpy as np

_REL_TOL = 3e-5   # float32-level slack (the reference runs faiss in float32), relative to max(1, k-th squared distance)


def _int_matrix(x, shape):
    a = np.asarray(x)
    if a.dtype.kind not in "iu":
        return None
    if a.shape != shape:
        return None
    return a.astype(np.int64)


def _is_solution_impl(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=np.float64)
        Q = np.asarray(problem["queries"], dtype=np.float64)
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(Q))):
            return False
        n_p, dim = P.shape
        n_q = Q.shape[0]
        k = int(problem["k"])
        k = min(k, n_p)
        if k < 1 or n_q < 1:
            return False
        if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
            return False
        idx = _int_matrix(solution["indices"], (n_q, k))
        if idx is None:
            return False
        dist_raw = np.asarray(solution["distances"])
        if dist_raw.dtype.kind not in "iuf" or dist_raw.shape != (n_q, k):
            return False
        dist = dist_raw.astype(np.float64)
        if not np.all(np.isfinite(dist)):
            return False
        if idx.min() < 0 or idx.max() >= n_p:
            return False

        pn = np.einsum("ij,ij->i", P, P)
        ok_sq = True   # distances are squared L2 distances (the reference / faiss IndexFlatL2 convention)
        ok_eu = True   # distances are true Euclidean distances (as worded in the description)
        step = max(1, int(4_000_000 // max(1, n_p)))
        for s in range(0, n_q, step):
            e = min(n_q, s + step)
            Qc = Q[s:e]
            ic = idx[s:e]
            dc = dist[s:e]
            # exact (float64) squared distances to every point
            S = (np.einsum("ij,ij->i", Qc, Qc)[:, None] + pn[None, :]) - 2.0 * (Qc @ P.T)
            np.maximum(S, 0.0, out=S)
            kth = np.partition(S, k - 1, axis=1)[:, k - 1]
            tol = _REL_TOL * np.maximum(1.0, kth)
            # squared distance to the returned points, computed directly
            Sr = np.zeros(ic.shape)
            for j in range(dim):
                diff = Qc[:, j][:, None] - P[ic, j]
                Sr += diff * diff
            # distinct indices per query
            srt = np.sort(ic, axis=1)
            if k > 1 and np.any(srt[:, 1:] == srt[:, :-1]):
                return False
            # the returned set must be a valid set of k nearest neighbours (ties / float32 noise allowed)
            if np.any(Sr > (kth + tol)[:, None]):
                return False
            # returned points must be ordered by (actual) distance, ascending
            if k > 1 and np.any(Sr[:, 1:] < Sr[:, :-1] - tol[:, None]):
                return False
            if np.any(dc < -1e-9):
                return False
            if ok_sq and np.any(np.abs(dc - Sr) > tol[:, None]):
                ok_sq = False
            if ok_eu and np.any(np.abs(dc * dc - Sr) > tol[:, None]):
                ok_eu = False
            if not (ok_sq or ok_eu):
                return False
            # reported distances ascending
            if k > 1 and np.any(dc[:, 1:] < dc[:, :-1] - 1e-9 * np.maximum(1.0, np.abs(dc[:, :-1]))):
                return False
        return bool(ok_sq or ok_eu)
    except Exception:
        return False


# --- BLAS oversubscription on busy many-core machines can make dense linear algebra orders of magnitude slower;
# run the check on a single BLAS thread when threadpoolctl (a scikit-learn dependency) is available.
try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None


def _single_thread():
    import contextlib
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        with _single_thread():
            return bool(_is_solution_impl(problem, solution))
    except Exception:
        return False
