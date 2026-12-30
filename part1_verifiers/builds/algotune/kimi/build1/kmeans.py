import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["X"], dtype=float)
        cluster_count = int(problem["k"])
        if points.ndim != 2 or len(points) == 0 or not np.all(np.isfinite(points)):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != len(points):
            return False
        labels = []
        for label in solution:
            if isinstance(label, (bool, np.bool_)) or not isinstance(label, (int, np.integer)):
                return False
            labels.append(int(label))
        labels = np.asarray(labels, dtype=int)
        if cluster_count < 1 or cluster_count > len(points) or np.any(labels < 0) or np.any(labels >= cluster_count):
            return False
        if len(np.unique(labels)) != cluster_count:
            return False
        centroids = np.stack([points[labels == cluster].mean(axis=0) for cluster in range(cluster_count)])
        all_distances = np.sum((points[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        own_distances = all_distances[np.arange(len(points)), labels]
        if np.any(own_distances > all_distances.min(axis=1) + 1e-7 * (1 + own_distances)):
            return False
        return True
    except Exception:
        return False
