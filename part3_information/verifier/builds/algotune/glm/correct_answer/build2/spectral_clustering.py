import numpy as np


def is_solution(problem, solution):
    try:
        n_clusters = int(problem["n_clusters"])
        labels = np.asarray(solution["labels"], dtype=int)
        if "n_clusters" in solution and solution["n_clusters"] != n_clusters:
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        n_samples = similarity.shape[0]
        if labels.shape != (n_samples,) or labels.min() < 0 or labels.max() >= n_clusters:
            return False
        if len(np.unique(labels)) != n_clusters:
            return False
        if similarity.shape != (n_samples, n_samples):
            return False
        from sklearn.cluster import SpectralClustering
        reference = SpectralClustering(
            n_clusters=n_clusters,
            affinity="precomputed",
            assign_labels="kmeans",
            random_state=42,
        ).fit_predict(similarity)
        return _permutation_ari(labels, reference) >= 0.80
    except Exception:
        return False


def _permutation_ari(labels_a, labels_b):
    from sklearn.metrics import adjusted_rand_score
    return adjusted_rand_score(labels_a, labels_b)

