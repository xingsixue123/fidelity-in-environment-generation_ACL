import numbers
import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        raw_labels = np.asarray(solution, dtype=object)
        if data.ndim != 2 or raw_labels.shape != (len(data),) or not np.all(np.isfinite(data)):
            return False
        labels = []
        for value in raw_labels:
            if not isinstance(value, numbers.Integral) or isinstance(value, (bool, np.bool_)):
                return False
            labels.append(int(value))
        if any(label < 0 or label >= k for label in labels) or set(labels) != set(range(k)):
            return False
        labels_array = np.asarray(labels, dtype=int)
        centroids = np.vstack([np.mean(data[labels_array == cluster], axis=0) for cluster in range(k)])
        inertia = float(np.sum((data - centroids[labels_array]) ** 2))
        reference = KMeans(n_clusters=k, random_state=42).fit(data)
        return bool(inertia <= 1.05 * float(reference.inertia_) + 1e-8)
    except Exception:
        return False
