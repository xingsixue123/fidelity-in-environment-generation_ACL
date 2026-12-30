import numpy as np
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
from sklearn.metrics import silhouette_score
import scipy.sparse.csgraph


def _ari(a, b):
    return float(adjusted_rand_score(a, b))


def _nmi(a, b):
    return float(normalized_mutual_info_score(a, b))


def _cluster_properties(similarity, labels):
    labels = np.asarray(labels, dtype=int)
    unique = np.unique(labels)
    within = []
    between = []
    pair_hits = 0
    pair_total = 0
    flat = similarity[np.triu_indices(len(similarity), 1)]
    threshold = np.partition(flat, max(0, len(flat) - max(1, len(flat) // 10)))[-max(1, len(flat) // 10)]
    rows, columns = np.triu_indices(len(similarity), 1)
    selected = flat >= threshold
    pair_total = max(1, int(np.sum(selected)))
    pair_hits = int(np.sum(selected & (labels[rows] == labels[columns])))
    for i in range(len(labels)):
        same = labels == labels[i]
        if np.any(same & (np.arange(len(labels)) != i)):
            within.append(float(np.mean(similarity[i, same & (np.arange(len(labels)) != i)])))
        if np.any(~same):
            between.append(float(np.mean(similarity[i, ~same])))
    margin = float(np.mean(within) - np.mean(between))
    silhouette = float(silhouette_score(np.sqrt(np.maximum(0.0, 1.0 - similarity)), labels)) if len(unique) > 1 else -1.0
    degrees = similarity.sum(axis=1)
    total_degree = float(degrees.sum())
    same_pairs = 0.0
    for i in range(len(labels)):
        for j in range(i + 1, len(labels)):
            if labels[i] == labels[j]:
                same_pairs += float(similarity[i, j])
    modularity = 2.0 * same_pairs / total_degree - float(np.sum(degrees ** 2)) / total_degree ** 2 if total_degree > 0 else -1.0
    cut = 0.0
    for cluster in unique:
        members = labels == cluster
        cut += float(np.sum(similarity[np.ix_(members, ~members)])) / max(1.0, float(np.sum(degrees[members])))
    return margin, pair_hits / pair_total, silhouette, modularity, cut


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or k <= 0:
            return False
        n = len(similarity)
        label_values = solution["labels"]
        if isinstance(label_values, np.ndarray):
            label_values = label_values.tolist()
        if not isinstance(label_values, list) or len(label_values) != n:
            return False
        if not all(isinstance(value, (int, np.integer, float, np.floating)) and float(value).is_integer() and float(value) >= 0 for value in label_values):
            return False
        labels = np.asarray(label_values, dtype=int)
        unique = np.unique(labels)
        required_count = min(k, n) if k < n else n
        if len(unique) != required_count:
            return False
        if n == 1:
            return True
        clipped = np.clip(similarity, 0.0, 1.0)
        np.fill_diagonal(clipped, 0.0)
        degree = clipped.sum(axis=1)
        safe_degree = np.maximum(degree, 1e-12)
        normalized = clipped / np.sqrt(safe_degree[:, None] * safe_degree[None, :])
        eigenvalues, eigenvectors = np.linalg.eigh(normalized)
        embedding = eigenvectors[:, -k:][:, ::-1]
        row_norms = np.linalg.norm(embedding, axis=1)
        embedding = embedding / np.maximum(row_norms[:, None], 1e-12)
        center_indices = [int(np.argmax(row_norms))]
        while len(center_indices) < min(k, n):
            center_rows = np.asarray(center_indices, dtype=int)
            distances = np.min(np.linalg.norm(embedding[:, None, :] - embedding[center_rows][None, :, :], axis=2), axis=1)
            distances[center_rows] = -np.inf
            center_indices.append(int(np.argmax(distances)))
        centers = embedding[np.asarray(center_indices, dtype=int)].copy()
        reference_labels = np.empty(n, dtype=int)
        for iteration in range(15):
            distances = np.stack([np.linalg.norm(embedding - center, axis=1) for center in centers], axis=1)
            reference_labels = np.argmin(distances, axis=1)
            new_centers = []
            for cluster in range(len(centers)):
                members = np.where(reference_labels == cluster)[0]
                previous = centers[cluster]
                new_centers.append(embedding[members].mean(axis=0) if len(members) else previous)
            if np.allclose(new_centers, centers, atol=1e-8):
                centers = new_centers
                break
            centers = new_centers
        if k >= n:
            reference_labels = np.arange(n)
        reference = _cluster_properties(similarity, reference_labels)
        answer = _cluster_properties(similarity, labels)
        off_diagonal = similarity[np.triu_indices(n, 1)]
        eigengap = float(np.sort(eigenvalues)[-1] - np.sort(eigenvalues)[-min(k, len(eigenvalues) - 1)])
        connected_components = scipy.sparse.csgraph.connected_components(clipped > 1e-12, directed=False)[0]
        weak = off_diagonal.std() < 1e-3 or eigengap < 0.01 or connected_components > 1 or len(np.unique(reference_labels)) == 1
        ari = _ari(labels, reference_labels)
        nmi = _nmi(labels, reference_labels)
        slack = 0.20 if weak else 0.10
        floor_slack = 0.20 if weak else 0.18
        quality_threshold = 0.50 if weak else 0.65
        signal_margin = 0.02 if weak else 0.05
        pair_threshold = 0.50 if weak else 0.60
        silhouette_margin = -0.02 if weak else 0.06
        modularity_threshold = -0.02 if weak else 0.04
        signals = [answer[0] >= signal_margin, answer[1] >= pair_threshold, answer[2] >= silhouette_margin, answer[3] >= modularity_threshold]
        floors = answer[4] <= reference[4] + floor_slack and answer[2] >= reference[2] - (0.20 if weak else 0.10)
        if not floors:
            return False
        shortcut_patterns = [np.argmax(clipped[:, :min(k, n)], axis=1), np.arange(n) % min(k, n)]
        shortcut_match = any(_ari(labels, pattern) > 0.98 for pattern in shortcut_patterns)
        if shortcut_match and not (_ari(labels, reference_labels) >= 0.999 and sum(signals) >= 2):
            return False
        if np.isnan(reference).any() or np.isnan(answer).any():
            return False
        if (ari >= quality_threshold or nmi >= quality_threshold or answer[4] <= reference[4] + slack):
            if weak and sum(signals) < 2:
                return False
            return sum(signals) >= (1 if not weak else 2)
        if sum(signals) >= 3 and not weak:
            return True
        return False
    except Exception:
        return False
