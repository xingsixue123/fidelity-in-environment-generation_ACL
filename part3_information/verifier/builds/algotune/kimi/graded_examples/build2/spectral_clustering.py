import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        labels = np.asarray(solution["labels"])
        clusters = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or labels.shape != (len(similarity),):
            return False
        if not np.all(np.isfinite(similarity)) or not np.issubdtype(labels.dtype, np.integer):
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != clusters:
            return False
        labels = labels.astype(np.int64, copy=False)
        if np.any(labels < 0) or np.any(labels >= clusters) or len(np.unique(labels)) != clusters:
            return False
        model = SpectralClustering(n_clusters=clusters, affinity="precomputed", assign_labels="kmeans", random_state=42)
        reference = model.fit_predict(similarity)
        if adjusted_rand_score(reference, labels) < 0.5 or normalized_mutual_info_score(reference, labels) < 0.5:
            return False
        if len(labels) > clusters:
            starts = (0, max(0, len(labels) // 2 - clusters // 2), max(0, len(labels) - clusters))
            candidates = [np.argmax(similarity[:, :clusters], axis=1)]
            for start in starts:
                candidates.append(np.argmax(similarity[:, start:start + clusters], axis=1))
            for candidate in candidates:
                if float(np.mean(labels == candidate)) >= 0.985:
                    return False
                if adjusted_rand_score(labels, candidate) >= 0.985:
                    return False
                if normalized_mutual_info_score(labels, candidate) >= 0.985:
                    return False
        return True
    except BaseException:
        return False
