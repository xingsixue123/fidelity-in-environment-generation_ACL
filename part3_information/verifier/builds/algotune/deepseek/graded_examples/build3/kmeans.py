import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        if X.ndim != 2:
            return False
        n = X.shape[0]
        k = int(problem["k"])
        if k <= 0:
            return False
        labels = np.asarray(solution)
        if labels.shape != (n,):
            return False
        if labels.dtype.kind not in "iub":
            if labels.dtype.kind != "f":
                return False
            if not np.all(np.isfinite(labels)) or np.max(np.abs(labels - np.round(labels))) > 1e-9:
                return False
        labels = labels.astype(np.int64)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        # A meaningful k-means answer uses all k requested clusters.
        if len(set(int(v) for v in labels)) != k:
            return False
        return True
    except Exception:
        return False
