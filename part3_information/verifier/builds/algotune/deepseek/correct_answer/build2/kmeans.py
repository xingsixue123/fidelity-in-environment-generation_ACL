import warnings

import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if data.ndim != 2 or k <= 0:
            return False
        n_samples, n_features = data.shape

        labels_raw = np.asarray(solution)
        if labels_raw.ndim != 1 or labels_raw.size != n_samples:
            return False
        labels = np.asarray(labels_raw, dtype=float)
        if not np.all(np.isfinite(labels)):
            return False
        if np.any(labels != np.floor(labels)):
            return False
        labels = labels.astype(np.int64)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        used = np.unique(labels)
        if used.size != min(k, n_samples):
            return False

        sums = np.zeros((k, n_features), dtype=float)
        counts = np.bincount(labels, minlength=k).astype(float)
        np.add.at(sums, labels, data)
        achieved = float(np.sum(data * data))
        for j in used:
            if counts[j] > 0:
                achieved -= float(np.dot(sums[j], sums[j]) / counts[j])
        achieved = max(0.0, achieved)

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = KMeans(n_clusters=k, n_init=3, random_state=0)
            model.fit(data)
        reference = float(model.inertia_)
        if achieved > reference * 1.12 + 1e-8:
            return False
        return True
    except Exception:
        return False
