import numpy as np
from scipy.spatial.distance import pdist, squareform
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _labels_from_reference(problem):
    S = np.asarray(problem["similarity_matrix"], dtype=float)
    S = np.clip((S + S.T) / 2, 0, 1)
    np.fill_diagonal(S, 0)
    degrees = S.sum(axis=1)
    inverse = np.zeros_like(degrees)
    positive = degrees > 0
    inverse[positive] = 1 / np.sqrt(degrees[positive])
    normalized = np.eye(len(S)) - (inverse[:, None] * S * inverse[None, :])
    _, vectors = np.linalg.eigh(normalized)
    embedding = vectors[:, -problem["n_clusters"]:]
    norms = np.linalg.norm(embedding, axis=1)
    valid = norms > 0
    embedding[valid] /= norms[valid, None]
    embedding[~valid] = 0
    chosen_indices = [0]
    while len(chosen_indices) < problem["n_clusters"]:
        distance_to_chosen = np.min(np.linalg.norm(embedding[:, None, :] - embedding[chosen_indices][None, :, :], axis=2), axis=1)
        distance_to_chosen[chosen_indices] = -np.inf
        chosen_indices.append(int(np.argmax(distance_to_chosen)))
    chosen = embedding[chosen_indices].copy()
    labels = np.zeros(len(S), dtype=int)
    for iteration in range(15):
        distances = np.linalg.norm(embedding[:, None, :] - np.asarray(chosen)[None, :, :], axis=2)
        labels = np.argmin(distances, axis=1)
        for cluster in range(problem["n_clusters"]):
            members = labels == cluster
            if np.any(members):
                chosen[cluster] = embedding[members].mean(axis=0)
    return labels


def _shortcut_labels(problem):
    S = np.asarray(problem["similarity_matrix"], dtype=float)
    S = np.clip((S + S.T) / 2, 0, 1)
    np.fill_diagonal(S, 0)
    degrees = S.sum(axis=1)
    inverse = np.zeros_like(degrees)
    positive = degrees > 0
    inverse[positive] = 1 / np.sqrt(degrees[positive])
    normalized = np.eye(len(S)) - (inverse[:, None] * S * inverse[None, :])
    _, vectors = np.linalg.eigh(normalized)
    for start in range(max(0, len(S) - problem["n_clusters"]) + 1):
        embedding = vectors[:, start:start + problem["n_clusters"]]
        return np.argmax(embedding, axis=1)
    return None


def _quality(S, labels, k):
    unique = np.unique(labels)
    margin = None
    within, between, within_count, between_count = [], [], 0, 0
    for i in range(len(labels)):
        for j in range(i + 1, len(labels)):
            if labels[i] == labels[j]:
                within.append(S[i, j]); within_count += 1
            else:
                between.append(S[i, j]); between_count += 1
    if within_count and between_count:
        margin = float(np.mean(within) - np.mean(between))
    upper = np.triu_indices(len(S), 1)
    threshold = np.percentile(S[upper], 90)
    top = S[upper] >= threshold
    same = labels[upper[0][top]] == labels[upper[1][top]]
    pair_rate = float(np.mean(same)) if same.size else 0.0
    distance = np.sqrt(np.maximum(0.0, 1.0 - S))
    np.fill_diagonal(distance, 0)
    try:
        silhouette = float(silhouette_score(distance, labels, metric="precomputed")) if len(unique) > 1 and len(unique) < len(labels) else -1.0
    except Exception:
        silhouette = -1.0
    edge_weight = S[upper].sum()
    denominator = edge_weight * (1 - 1 / k)
    modularity = 0.0
    if denominator > 0:
        cluster_sizes = np.array([(labels == cluster).sum() for cluster in unique])
        modularity = float((edge_weight - sum(size * (size - 1) / 2 for size in cluster_sizes)) / denominator)
    return margin, pair_rate, silhouette, modularity


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        S = np.asarray(problem["similarity_matrix"], dtype=float)
        k = problem["n_clusters"]
        if S.ndim != 2 or S.shape[0] != S.shape[1]:
            return False
        labels_raw = solution.get("labels")
        if isinstance(labels_raw, np.ndarray):
            if type(labels_raw) is not np.ndarray or labels_raw.ndim != 1:
                return False
        elif not isinstance(labels_raw, (list, tuple)) or len(labels_raw) != len(S):
            return False
        labels = []
        for value in labels_raw:
            if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)):
                return False
            if float(value) != int(value) or int(value) < 0:
                return False
            labels.append(int(value))
        labels = np.asarray(labels)
        target = k if len(S) > k else len(S)
        if len(np.unique(labels)) != target:
            return False
        argmax = np.arange(target)
        if np.array_equal(labels, argmax) or any(np.array_equal(labels, np.roll(argmax, shift)) for shift in range(1, target)):
            return False
        try:
            reference = _labels_from_reference(problem)
            shortcut = _shortcut_labels(problem)
        except Exception:
            reference = None
            shortcut = None
        weak = np.std(S[np.triu_indices(len(S), 1)]) < 1e-3
        margin, pair_rate, silhouette, modularity = _quality(S, labels, k)
        signals = sum([margin is not None and margin >= (0.02 if weak else 0.05), pair_rate >= (0.50 if weak else 0.60), silhouette >= (-0.02 if weak else 0.06), modularity >= (-0.02 if weak else 0.04)])
        if reference is None:
            return not weak and signals >= 3
        ari = adjusted_rand_score(reference, labels)
        nmi = normalized_mutual_info_score(reference, labels)
        ncut = 0.0
        total = S.sum()
        for cluster in np.unique(labels):
            members = labels == cluster
            cut = S[np.ix_(members, ~members)].sum()
            degree = S[members].sum()
            ncut += cut / degree if degree > 0 else 0.0
        ref_ncut = 0.0
        for cluster in np.unique(reference):
            members = reference == cluster
            cut = S[np.ix_(members, ~members)].sum()
            degree = S[members].sum()
            ref_ncut += cut / degree if degree > 0 else 0.0
        agreement = ari >= (0.50 if weak else 0.65) or nmi >= (0.50 if weak else 0.65)
        if shortcut is not None and (np.array_equal(labels, shortcut) or adjusted_rand_score(shortcut, labels) >= 0.99):
            return adjusted_rand_score(reference, labels) >= 0.99 and signals >= 2
        reference_distance = np.sqrt(np.maximum(0.0, 1.0 - S))
        np.fill_diagonal(reference_distance, 0)
        reference_silhouette = silhouette_score(reference_distance, reference, metric="precomputed")
        agreement_floor = ncut <= ref_ncut + (0.20 if weak else 0.18)
        silhouette_floor = silhouette >= reference_silhouette - (0.02 if weak else 0.10)
        return (agreement or ncut <= ref_ncut + 0.10) and signals >= 1 and agreement_floor and silhouette_floor
    except Exception:
        return False
