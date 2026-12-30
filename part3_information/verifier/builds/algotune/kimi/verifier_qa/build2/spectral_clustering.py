import numpy as np
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def _farthest_first_labels(embedding, k):
    n = len(embedding)
    centers = [embedding[0].copy()]
    closest = np.sum((embedding - centers[0]) ** 2, axis=1)
    for _ in range(1, k):
        centers.append(embedding[int(np.argmax(closest))].copy())
        closest = np.minimum(closest, np.sum((embedding - centers[-1]) ** 2, axis=1))
    centers = np.asarray(centers)
    labels = np.zeros(n, dtype=int)
    for _ in range(15):
        distances = np.sum((embedding[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(distances, axis=1)
        updated = centers.copy()
        for cluster in range(k):
            selected = embedding[labels == cluster]
            if len(selected):
                updated[cluster] = np.mean(selected, axis=0)
        centers = updated
    distances = np.sum((embedding[:, None, :] - centers[None, :, :]) ** 2, axis=2)
    return np.argmin(distances, axis=1)


def _partition_measures(similarity, labels):
    n = len(labels)
    degree = np.sum(similarity, axis=1)
    clusters = np.unique(labels)
    volumes = np.asarray([np.sum(degree[labels == cluster]) for cluster in clusters])
    within_weights = np.asarray([np.sum(similarity[np.ix_(labels == cluster, labels == cluster)]) for cluster in clusters])
    positive = volumes > 0.0
    ncut = float(np.sum((volumes[positive] - within_weights[positive]) / volumes[positive]))
    total_weight = float(np.sum(similarity))
    if total_weight > 0.0:
        modularity = float(np.sum(within_weights / total_weight - (volumes / total_weight) ** 2))
    else:
        modularity = 0.0
    rows, columns = np.triu_indices(n, 1)
    pair_similarities = similarity[rows, columns]
    same = labels[rows] == labels[columns]
    if np.any(same) and np.any(~same):
        margin = float(np.mean(pair_similarities[same]) - np.mean(pair_similarities[~same]))
    else:
        margin = -np.inf
    if len(pair_similarities):
        count = max(1, int(np.ceil(0.10 * len(pair_similarities))))
        selected = np.argsort(-pair_similarities, kind="stable")[:count]
        pair_rate = float(np.mean(same[selected]))
    else:
        pair_rate = 0.0
    distances = np.sqrt(np.clip(1.0 - similarity, 0.0, None))
    np.fill_diagonal(distances, 0.0)
    silhouettes = np.zeros(n, dtype=float)
    for i in range(n):
        own = labels == labels[i]
        own[i] = False
        if not np.any(own):
            continue
        intra = float(np.mean(distances[i, own]))
        other_means = [float(np.mean(distances[i, labels == cluster])) for cluster in clusters if cluster != labels[i]]
        if not other_means:
            continue
        nearest = min(other_means)
        denominator = max(intra, nearest)
        if denominator > 0.0:
            silhouettes[i] = (nearest - intra) / denominator
    return ncut, float(np.mean(silhouettes)), (margin, pair_rate, float(np.mean(silhouettes)), modularity)


def _same_partition(first, second):
    return adjusted_rand_score(first, second) >= 1.0 - 1e-12


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "labels" not in solution:
            return False
        raw_labels = solution["labels"]
        if not isinstance(raw_labels, (list, tuple)) and type(raw_labels) is not np.ndarray:
            return False
        if np.asarray(raw_labels, dtype=object).ndim != 1:
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1]:
            return False
        n = len(similarity)
        k = int(problem["n_clusters"])
        if len(raw_labels) != n or k < 1:
            return False
        converted = []
        for value in raw_labels:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
                return False
            if not np.isfinite(value) or int(value) != value or value < 0:
                return False
            converted.append(int(value))
        labels = np.asarray(converted, dtype=int)
        required = n if n <= k else k
        if len(np.unique(labels)) != required:
            return False
        if n == 0:
            return True
        similarity = np.clip((similarity + similarity.T) * 0.5, 0.0, 1.0)
        if n <= k:
            return True
        np.fill_diagonal(similarity, 0.0)
        degree = np.sum(similarity, axis=1)
        inverse_sqrt = np.zeros(n, dtype=float)
        positive = degree > 0.0
        inverse_sqrt[positive] = 1.0 / np.sqrt(degree[positive])
        laplacian = np.eye(n) - inverse_sqrt[:, None] * similarity * inverse_sqrt[None, :]
        reference = None
        eigenvalues = None
        eigenvectors = None
        try:
            if n <= k:
                reference = np.arange(n, dtype=int)
                if n > 1:
                    eigenvalues, eigenvectors = np.linalg.eigh(laplacian)
            else:
                eigenvalues, eigenvectors = np.linalg.eigh(laplacian)
                embedding = eigenvectors[:, -k:]
                norms = np.linalg.norm(embedding, axis=1, keepdims=True)
                embedding = np.divide(embedding, norms, out=np.zeros_like(embedding), where=norms > 0.0)
                reference = _farthest_first_labels(embedding, k)
        except Exception:
            reference = None
        ncut, silhouette, signals = _partition_measures(similarity, labels)
        components = connected_components(similarity, directed=False, return_labels=False) if n else 1
        upper = similarity[np.triu_indices(n, 1)]
        weak = components != 1 or (len(upper) and np.std(upper) < 1e-3)
        if eigenvalues is not None and n > k:
            weak = weak or eigenvalues[k] - eigenvalues[k - 1] < 0.01
        elif reference is None:
            weak = True
        if weak:
            agreement_threshold, ncut_slack, floor_slack = 0.50, 0.20, 0.35
            margin_threshold, pair_threshold, silhouette_threshold, modularity_threshold = 0.02, 0.50, -0.02, -0.02
            silhouette_floor = 0.20
        else:
            agreement_threshold, ncut_slack, floor_slack = 0.65, 0.10, 0.18
            margin_threshold, pair_threshold, silhouette_threshold, modularity_threshold = 0.05, 0.60, 0.06, 0.04
            silhouette_floor = 0.10
        passed_signals = sum((signals[0] >= margin_threshold, signals[1] >= pair_threshold, signals[2] >= silhouette_threshold, signals[3] >= modularity_threshold))
        shortcut_patterns = []
        if n > k:
            for start in range(0, n - k + 1):
                shortcut_patterns.append(np.argmax(similarity[:, start:start + k], axis=1))
                original_window = np.asarray(problem["similarity_matrix"], dtype=float)[:, start:start + k]
                shortcut_patterns.append(np.argmax(original_window, axis=1))
                if eigenvectors is not None:
                    window = eigenvectors[:, start:start + k]
                    shortcut_patterns.append(np.argmax(window, axis=1))
                    norms = np.linalg.norm(window, axis=1, keepdims=True)
                    normalized = np.divide(window, norms, out=np.zeros_like(window), where=norms > 0.0)
                    shortcut_patterns.append(np.argmax(normalized, axis=1))
            shortcut_patterns.append(np.arange(n) % k)
            shortcut_patterns.append(np.arange(n) * k // n)
        for pattern in shortcut_patterns:
            if _same_partition(labels, pattern):
                return False
        near_shortcut = any(adjusted_rand_score(labels, pattern) >= 0.90 or normalized_mutual_info_score(labels, pattern) >= 0.90 for pattern in shortcut_patterns)
        if reference is None:
            return not weak and not near_shortcut and passed_signals >= 3
        ari = adjusted_rand_score(labels, reference)
        nmi = normalized_mutual_info_score(labels, reference)
        reference_ncut, reference_silhouette, _ = _partition_measures(similarity, reference)
        if ncut > reference_ncut + floor_slack or silhouette < reference_silhouette - silhouette_floor:
            return False
        full_agreement = _same_partition(labels, reference)
        if near_shortcut:
            return full_agreement and passed_signals >= 2
        if passed_signals < 1:
            return False
        return ari >= agreement_threshold or nmi >= agreement_threshold or ncut <= reference_ncut + ncut_slack
    except Exception:
        return False
