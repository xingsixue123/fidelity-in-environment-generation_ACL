import networkx as nx
import numpy as np


def _entropy(values):
    _, counts = np.unique(values, return_counts=True)
    probabilities = counts / counts.sum()
    return float(-np.sum(probabilities * np.log(probabilities)))


def _ari(first, second):
    first_classes = np.unique(first)
    second_classes = np.unique(second)
    contingency = np.array([[np.sum((first == a) & (second == b)) for b in second_classes] for a in first_classes])
    sum_comb_c = sum(comb * (comb - 1) // 2 for comb in contingency.sum(axis=1))
    sum_comb_k = sum(comb * (comb - 1) // 2 for comb in contingency.sum(axis=0))
    sum_comb = sum(comb * (comb - 1) // 2 for comb in contingency.ravel())
    n = len(first)
    total = n * (n - 1) // 2
    expected = sum_comb_c * sum_comb_k / total
    maximum = (sum_comb_c + sum_comb_k) / 2
    denominator = maximum - expected
    return 1.0 if abs(denominator) < 1e-15 else (sum_comb - expected) / denominator


def _nmi(first, second):
    first_classes = np.unique(first)
    second_classes = np.unique(second)
    contingency = np.array([[np.sum((first == a) & (second == b)) for b in second_classes] for a in first_classes])
    n = len(first)
    mutual = 0.0
    for a in range(contingency.shape[0]):
        for b in range(contingency.shape[1]):
            if contingency[a, b]:
                mutual += contingency[a, b] / n * np.log(n * contingency[a, b] / (contingency[a].sum() * contingency[:, b].sum()))
    denominator = (_entropy(first) + _entropy(second)) / 2
    return 1.0 if denominator < 1e-15 else max(0.0, mutual / denominator)


def _silhouette(distance, labels):
    clusters = np.unique(labels)
    if len(clusters) < 2:
        return -1.0
    scores = []
    for i in range(len(labels)):
        own = labels == labels[i]
        if np.sum(own) <= 1:
            return -1.0
        within = np.sum(distance[i, own]) / (np.sum(own) - 1)
        other = [np.mean(distance[i, labels == cluster]) for cluster in clusters if cluster != labels[i]]
        scores.append((min(other) - within) / max(within, min(other)))
    return float(np.mean(scores))


def _reference_labels(similarity, k):
    n = similarity.shape[0]
    if k >= n:
        return np.arange(n)
    degree = similarity.sum(axis=1)
    inverse = np.where(degree > 0, 1.0 / np.sqrt(np.maximum(degree, 1e-15)), 0.0)
    laplacian = np.eye(n) - (similarity * inverse[:, None]) * inverse[None, :]
    _, vectors = np.linalg.eigh(laplacian)
    embedding = vectors[:, :k]
    norms = np.linalg.norm(embedding, axis=1)
    embedding[norms > 1e-12] = embedding[norms > 1e-12] / norms[norms > 1e-12, None]
    squared = np.sum(embedding ** 2, axis=1)[:, None] + np.sum(embedding ** 2, axis=1)[None, :] - 2 * embedding @ embedding.T
    centers = [int(np.argmin(np.sum(embedding ** 2, axis=1)))]
    while len(centers) < k:
        distances = squared[:, centers].min(axis=1)
        centers.append(int(np.argmax(distances)))
    centers = embedding[centers].copy()
    labels = np.zeros(n, dtype=int)
    for _ in range(15):
        distances = np.sum(embedding ** 2, axis=1)[:, None] - 2 * embedding @ centers.T + np.sum(centers ** 2, axis=1)[None, :]
        labels = np.argmin(distances, axis=1)
        for cluster in range(k):
            members = embedding[labels == cluster]
            if len(members):
                centers[cluster] = members.mean(axis=0)
    return labels


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        raw = solution["labels"]
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        values = []
        for value in raw:
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or int(value) < 0:
                return False
            values.append(int(value))
        labels = np.asarray(values, dtype=int)
        S = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        n = S.shape[0]
        if S.shape != (n, n) or labels.shape != (n,) or not np.isfinite(S).all():
            return False
        used = np.unique(labels)
        if (n <= k and len(used) != n) or (n > k and len(used) != k):
            return False
        S = np.clip(S, 0.0, 1.0)
        np.fill_diagonal(S, 0.0)
        off = S[np.triu_indices(n, 1)]
        disconnected = len(list(nx.connected_components(nx.from_numpy_array(S, edge_attr="weight")))) > 1 if n else False
        eigenvalues = np.linalg.eigvalsh(np.eye(n) - (S * np.where(S.sum(axis=1) > 0, 1 / np.sqrt(np.maximum(S.sum(axis=1), 1e-15)), 0)[:, None]) * np.where(S.sum(axis=1) > 0, 1 / np.sqrt(np.maximum(S.sum(axis=1), 1e-15)), 0)[None, :])
        eigengap = float(eigenvalues[min(k, n - 1)] - eigenvalues[k - 1]) if k < n else 0.0
        weak = float(np.std(off)) < 1e-3 or eigengap < 0.01 or disconnected
        ari_threshold, nmi_threshold, ncut_slack = (0.50, 0.50, 0.20) if weak else (0.65, 0.65, 0.10)
        margin, pair_threshold, silhouette_floor, modularity_floor = (0.02, 0.50, -0.02, -0.02) if weak else (0.05, 0.60, 0.06, 0.04)
        reference = _reference_labels(S, k)
        ari, nmi = _ari(labels, reference), _nmi(labels, reference)
        same = (labels[:, None] == labels[None, :]) & ~np.eye(n, dtype=bool)
        within = float(np.sum(S[same])) / 2.0
        between = float(np.sum(S[~same])) / 2.0
        ncut = 1.0 if within + between <= 1e-15 else within / (within + between)
        try:
            reference_ncut = 0.0
            ref_same = (reference[:, None] == reference[None, :]) & ~np.eye(n, dtype=bool)
            ref_within = float(np.sum(S[ref_same])) / 2.0
            ref_between = float(np.sum(S[~ref_same])) / 2.0
            reference_ncut = 1.0 if ref_within + ref_between <= 1e-15 else ref_within / (ref_within + ref_between)
        except Exception:
            reference_ok = False
        else:
            reference_ok = True
        quality = ari >= ari_threshold or nmi >= nmi_threshold or (reference_ok and ncut <= reference_ncut + ncut_slack)
        within_mean = float(np.mean(S[same])) if np.any(same) else 0.0
        between_mean = float(np.mean(S[~same])) if np.any(~same) else 0.0
        pairs = [(S[i, j], labels[i] == labels[j]) for i in range(n) for j in range(i + 1, n)]
        pairs.sort(key=lambda item: item[0], reverse=True)
        top_count = max(1, int(0.1 * len(pairs)))
        pair_rate = float(np.mean([same for _, same in pairs[:top_count]]))
        distance = np.sqrt(np.maximum(0.0, 1.0 - S))
        silhouette = _silhouette(distance, labels)
        reference_silhouette = _silhouette(distance, reference)
        degree = S.sum(axis=1)
        two_m = float(degree.sum())
        modularity = (float(np.sum(S[same])) - float(np.sum(np.outer(degree, degree)[same]) / (2 * two_m))) / (2 * two_m) if two_m > 1e-15 else 0.0
        signals = [
            within_mean - between_mean >= margin,
            pair_rate >= pair_threshold,
            silhouette >= silhouette_floor,
            modularity >= modularity_floor,
        ]
        signal_count = sum(signals)
        floors = ncut <= (reference_ncut + (0.35 if weak else 0.18) if reference_ok else 1.0) and silhouette >= (reference_silhouette - (0.20 if weak else 0.10) if reference_ok else -1.0)
        shortcut = False
        if k <= n:
            for start in range(0, min(n, k) if k < n else 1):
                window = np.arange(start, start + min(k, n))
                if labels.shape == window.shape and np.array_equal(labels, window):
                    shortcut = True
        if shortcut:
            return False
        if not reference_ok:
            return (not weak) and signal_count >= 3 and floors
        if not quality:
            return False
        return signal_count >= 2 and floors
    except Exception:
        return False
