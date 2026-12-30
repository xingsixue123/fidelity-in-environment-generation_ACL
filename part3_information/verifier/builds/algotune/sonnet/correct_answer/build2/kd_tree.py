import numpy as np

# float32 arithmetic (faiss, numpy float32) evaluates |q-p|^2 with error ~ a few units of
# eps32 * (|q|^2 + |p|^2); allow 40 * eps32 relative to that scale.
_REL = 40 * 1.1920929e-07


def _int_matrix(x):
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    return None


def _real_matrix(x):
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=np.float64)
        Q = np.asarray(problem["queries"], dtype=np.float64)
        k = int(problem["k"])
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        nP, d = P.shape
        nQ = Q.shape[0]
        k = min(k, nP)
        if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
            return False
        I = _int_matrix(solution["indices"])
        R = _real_matrix(solution["distances"])
        if I is None or R is None:
            return False
        if I.shape != (nQ, k) or R.shape != (nQ, k):
            return False
        if k == 0 or nQ == 0:
            return True
        if I.min() < 0 or I.max() >= nP:
            return False
        # no repeated neighbours for one query
        Is = np.sort(I, axis=1)
        if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
            return False
        p2 = np.einsum("ij,ij->i", P, P)
        q2 = np.einsum("ij,ij->i", Q, Q)
        pmax2 = float(p2.max())
        # distance convention: the reference (faiss IndexFlatL2) reports SQUARED L2 distances, the
        # description says "Euclidean distance"; accept either, but consistently for the whole answer.
        sq_ok = True
        l2_ok = True
        step = max(1, int(2_000_000 // max(nP, 1)))
        for s in range(0, nQ, step):
            Qc = Q[s:s + step]
            D2 = q2[s:s + step, None] + p2[None, :] - 2.0 * (Qc @ P.T)
            np.maximum(D2, 0.0, out=D2)
            tol_row = _REL * (q2[s:s + step] + pmax2) + 1e-12
            Ic = I[s:s + step]
            Rc = R[s:s + step]
            rows = np.arange(len(Qc))[:, None]
            t = D2[rows, Ic]                      # true squared distances of the reported neighbours
            kth = np.partition(D2, k - 1, axis=1)[:, k - 1] if k <= nP else None
            tol = tol_row[:, None]
            # reported neighbours must be a valid set of k nearest neighbours (ties up to float noise)
            if np.any(t.max(axis=1) > kth + tol_row):
                return False
            # sorted by increasing distance
            if k > 1 and np.any(np.diff(t, axis=1) < -tol):
                return False
            if sq_ok and np.any(np.abs(Rc - t) > tol):
                sq_ok = False
            if l2_ok and (np.any(Rc < 0) or np.any(np.abs(Rc * Rc - t) > tol)):
                l2_ok = False
            if not (sq_ok or l2_ok):
                return False
        return bool(sq_ok or l2_ok)
    except Exception:
        return False
