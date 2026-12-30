import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=float)
        Q = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        npts = P.shape[0]
        nq = Q.shape[0]
        if k <= 0 or k > npts:
            return False
        if not isinstance(solution, dict):
            return False
        if "indices" not in solution or "distances" not in solution:
            return False
        I = np.asarray(solution["indices"])
        D = np.asarray(solution["distances"], dtype=float)
        if I.shape != (nq, k) or D.shape != (nq, k):
            return False
        if not np.all(np.isfinite(D)):
            return False
        # Indices must be integers in range.
        if I.dtype.kind not in "iub":
            if I.dtype.kind != "f" or not np.all(np.isfinite(I)) or np.max(np.abs(I - np.round(I))) > 1e-9:
                return False
        I = I.astype(np.int64)
        if np.any(I < 0) or np.any(I >= npts):
            return False

        # Compute exact squared L2 distances (the reference/faiss convention).
        try:
            sq = ((Q ** 2).sum(axis=1)[:, None] + (P ** 2).sum(axis=1)[None, :]
                  - 2.0 * (Q @ P.T))
        except (ValueError, MemoryError):
            return False
        sq = np.maximum(sq, 0.0)
        true_sorted = np.sort(sq, axis=1)[:, :k]

        rtol = 2e-4
        atol = 1e-5
        # Returned distances are sorted ascending.
        if np.any(np.diff(D, axis=1) < -atol - rtol * np.abs(D[:, :-1])):
            return False
        # The returned multiset of distances must be the k nearest distances.
        if np.any(np.abs(D - true_sorted) > atol + rtol * np.abs(true_sorted)):
            return False
        # Distances must correspond to the returned indices.
        got = np.take_along_axis(sq, I, axis=1)
        if np.any(np.abs(D - got) > atol + rtol * np.abs(got)):
            return False
        # Neighbours are distinct within each query.
        for row in I:
            if len(set(int(x) for x in row)) != k:
                return False
        return True
    except Exception:
        return False
