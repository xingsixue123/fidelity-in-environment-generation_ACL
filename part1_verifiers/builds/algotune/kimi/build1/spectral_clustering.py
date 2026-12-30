import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        cluster_count = int(problem["n_clusters"])
        labels = solution["labels"]
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or not np.all(np.isfinite(similarity)):
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != cluster_count:
            return False
        if not isinstance(labels, (list, tuple, np.ndarray)) or len(labels) != len(similarity):
            return False
        submitted = []
        for label in labels:
            if isinstance(label, (bool, np.bool_)) or not isinstance(label, (int, np.integer)):
                return False
            submitted.append(int(label))
        if len(set(submitted)) != cluster_count:
            return False
        if cluster_count >= len(similarity):
            expected = list(range(len(similarity)))
        else:
            model = SpectralClustering(
                n_clusters=cluster_count,
                affinity="precomputed",
                assign_labels="kmeans",
                random_state=42,
            )
            expected = model.fit_predict(similarity).tolist()
        ari = adjusted_rand_score(expected, submitted)
        nmi = normalized_mutual_info_score(expected, submitted)
        return bool(ari >= 0.9 and nmi >= 0.9)
    except Exception:
        return False
