import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1]:
            return False
        n = len(similarity)
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != k:
            return False
        raw_labels = solution["labels"]
        if not isinstance(raw_labels, (list, tuple, np.ndarray)) or len(raw_labels) != n:
            return False
        labels = []
        for label in raw_labels:
            if isinstance(label, (bool, np.bool_)):
                return False
            value = int(label)
            if float(label) != value or not 0 <= value < k:
                return False
            labels.append(value)
        labels = np.asarray(labels, dtype=int)
        if len(np.unique(labels)) != k:
            return False
        if k >= n:
            reference = np.arange(n)
        elif n == 0:
            reference = np.array([], dtype=int)
        else:
            model = SpectralClustering(
                n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=42
            )
            reference = model.fit_predict(similarity)
        ari = adjusted_rand_score(reference, labels)
        nmi = normalized_mutual_info_score(reference, labels)
        return bool(ari >= 0.9 and nmi >= 0.9)
    except BaseException:
        return False
