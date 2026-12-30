import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        labels = np.asarray(solution)
        clusters = int(problem["k"])
        if data.ndim != 2 or labels.shape != (len(data),) or clusters < 1:
            return False
        if not np.all(np.isfinite(data)) or not np.issubdtype(labels.dtype, np.integer):
            return False
        labels = labels.astype(np.int64, copy=False)
        if np.any(labels < 0) or np.any(labels >= clusters):
            return False

        def inertia(assignments):
            total = 0.0
            for cluster in range(clusters):
                members = data[assignments == cluster]
                if len(members):
                    center = np.mean(members, axis=0)
                    total += float(np.sum((members - center) ** 2))
            return total

        candidate_cost = inertia(labels)
        reference = KMeans(n_clusters=clusters, random_state=42, n_init=1).fit(data)
        reference_cost = float(reference.inertia_)
        return bool(np.isfinite(candidate_cost) and candidate_cost <= reference_cost + 0.02 * max(1.0, reference_cost))
    except BaseException:
        return False
