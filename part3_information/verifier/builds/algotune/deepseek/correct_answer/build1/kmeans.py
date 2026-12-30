import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if x.ndim != 2 or len(x) == 0 or k <= 0 or k > len(x):
            return False
        if not np.all(np.isfinite(x)):
            return False
        if isinstance(solution, dict):
            return False
        labels = np.asarray(solution)
        if labels.ndim != 1 or labels.shape[0] != len(x):
            return False
        if not np.all(np.isfinite(np.asarray(labels, dtype=float))):
            return False
        if np.any(np.abs(np.asarray(labels, dtype=float) - np.round(np.asarray(labels, dtype=float))) > 1e-9):
            return False
        labels = np.round(np.asarray(labels, dtype=float)).astype(int)
        uniq = np.unique(labels)
        if uniq.size != k:
            return False
        centroids = np.vstack([x[labels == c].mean(axis=0) for c in uniq])
        pos = {int(c): i for i, c in enumerate(uniq)}
        d2 = np.sum((x[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        assigned = np.array([d2[i, pos[int(labels[i])]] for i in range(len(x))])
        nearest = d2.min(axis=1)
        if np.any(assigned > nearest * (1.0 + 1e-6) + 1e-9):
            return False
        return True
    except Exception:
        return False
