"""Validator for kd_tree (k nearest neighbours, Euclidean).

solution = {"indices": Q x k, "distances": Q x k}.  Accepted iff for every query
  * the k indices are distinct integers in [0, N),
  * they are a valid set of k nearest neighbours: each reported point's true squared distance is <= the true k-th
    smallest squared distance (ties are interchangeable),
  * the reported distances are sorted ascending and equal the true distances of the reported points.
The benchmark's reference (faiss IndexFlatL2) reports *squared* L2 distances while the description speaks of
"Euclidean distances"; both conventions are accepted (one convention for the whole answer).  Tolerances are
5e-6 * (|q|^2 + |p|^2) on squared distances (float32 expansion noise of the reference is about 5e-7 of that scale).
"""
import numpy as np

_REL = 5e-6


def _int_matrix(x, shape):
    a = np.asarray(x)
    if a.shape != shape:
        raise ValueError("bad shape")
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        r = np.rint(a)
        if not np.all(np.isfinite(a)) or np.any(r != a):
            raise ValueError("non integral")
        return r.astype(np.int64)
    raise ValueError("bad dtype")


def _is_solution(problem, solution):
    try:
        P = np.asarray(problem["points"], dtype=float)
        Q = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1] or not (np.all(np.isfinite(P)) and np.all(np.isfinite(Q))):
            return False
        N, dim = P.shape
        nq = Q.shape[0]
        k = min(k, N)
        if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
            return False
        I = _int_matrix(solution["indices"], (nq, k))
        Draw = np.asarray(solution["distances"])
        if Draw.dtype.kind not in "biuf" or Draw.shape != (nq, k):
            return False
        D = Draw.astype(float)
        if nq == 0 or k == 0:
            return True
        if not np.all(np.isfinite(D)) or np.any(D < 0):
            return False
        if I.min() < 0 or I.max() >= N:
            return False
        Is = np.sort(I, axis=1)
        if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
            return False
        pn = np.einsum("ij,ij->i", P, P)
        qn = np.einsum("ij,ij->i", Q, Q)
        true_sq = np.empty((nq, k))
        tau = np.empty(nq)
        block = max(1, int(2e7 // max(N, 1)))
        for s in range(0, nq, block):
            e = min(nq, s + block)
            D2 = qn[s:e, None] + pn[None, :] - 2.0 * (Q[s:e] @ P.T)
            np.maximum(D2, 0.0, out=D2)
            tau[s:e] = np.partition(D2, k - 1, axis=1)[:, k - 1]
            diff = Q[s:e, None, :] - P[I[s:e]]
            true_sq[s:e] = np.einsum("ijk,ijk->ij", diff, diff)
        tol = _REL * (qn[:, None] + pn[I]) + 1e-12
        # valid k-NN set
        if np.any(true_sq > tau[:, None] + tol):
            return False
        # reported distances: squared or Euclidean convention, consistently
        ok_conv = False
        for rep_sq in (D, D * D):
            tol_r = tol
            if np.all(np.abs(rep_sq - true_sq) <= tol_r):
                if k == 1 or np.all(rep_sq[:, 1:] >= rep_sq[:, :-1] - (tol[:, 1:] + tol[:, :-1])):
                    ok_conv = True
                    break
        return bool(ok_conv)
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
