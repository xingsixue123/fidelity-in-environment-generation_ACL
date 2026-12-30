from numbers import Real

import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _same_partition(first, second):
    if len(first) != len(second):
        return False
    mapping = {}
    reverse = {}
    for a, b in zip(first, second):
        if (a in mapping and mapping[a] != b) or (b in reverse and reverse[b] != a):
            return False
        mapping[a] = b
        reverse[b] = a
    return True


def _farthest_first_labels(embedding, k):
    n = len(embedding)
    centers = [embedding[0].copy()]
    selected = [0]
    nearest = np.sum((embedding - centers[0]) ** 2, axis=1)
    for _ in range(1, k):
        nearest[selected] = -np.inf
        index = int(np.argmax(nearest))
        selected.append(index)
        centers.append(embedding[index].copy())
        distance = np.sum((embedding - centers[-1]) ** 2, axis=1)
        nearest = np.minimum(nearest, distance)
    centers = np.asarray(centers)
    labels = np.zeros(n, dtype=int)
    for _ in range(15):
        distances = np.sum((embedding[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(distances, axis=1)
        for cluster in range(k):
            members = embedding[labels == cluster]
            if len(members):
                centers[cluster] = np.mean(members, axis=0)
    distances = np.sum((embedding[:, None, :] - centers[None, :, :]) ** 2, axis=2)
    return np.argmin(distances, axis=1)


def _ncut(similarity, labels):
    total = 0.0
    for label in np.unique(labels):
        mask = labels == label
        if not np.any(mask) or np.all(mask):
            continue
        cut = float(np.sum(similarity[np.ix_(mask, ~mask)]))
        volume = float(np.sum(similarity[mask]))
        if cut == 0.0:
            continue
        if volume <= 0.0:
            return float("inf")
        total += cut / volume
    return total


def _silhouette(distance, labels):
    if len(np.unique(labels)) < 2 or len(np.unique(labels)) >= len(labels):
        return -1.0
    try:
        value = float(silhouette_score(distance, labels, metric="precomputed"))
        return value if np.isfinite(value) else -1.0
    except Exception:
        return -1.0


def _signals(similarity, distance, labels, thresholds):
    n = len(labels)
    margin = -np.inf
    pair_rate = 0.0
    if n > 1:
        within_sum = 0.0
        within_count = 0
        for label in np.unique(labels):
            mask = labels == label
            count = int(np.sum(mask))
            within_sum += float(np.sum(similarity[np.ix_(mask, mask)]))
            within_count += count * (count - 1)
        pair_count = n * (n - 1)
        between_count = pair_count - within_count
        if within_count and between_count:
            margin = within_sum / within_count - (float(np.sum(similarity)) - within_sum) / between_count
        rows, columns = np.triu_indices(n, 1)
        similarities = similarity[rows, columns]
        take = max(1, int(0.1 * len(similarities)))
        top = np.argpartition(similarities, len(similarities) - take)[-take:]
        pair_rate = float(np.mean(labels[rows[top]] == labels[columns[top]]))
    silhouette = _silhouette(distance, labels)
    degree = np.sum(similarity, axis=1)
    total = float(np.sum(degree))
    modularity = 0.0
    if total > 0.0:
        for label in np.unique(labels):
            mask = labels == label
            internal = float(np.sum(similarity[np.ix_(mask, mask)]))
            expected = float(np.sum(degree[mask]) ** 2) / total
            modularity += (internal - expected) / total
    values = (margin, pair_rate, silhouette, modularity)
    return values, sum(bool(value >= threshold) for value, threshold in zip(values, thresholds))


def _disconnected(similarity):
    n = len(similarity)
    seen = {0}
    stack = [0]
    while stack:
        node = stack.pop()
        for neighbor in np.flatnonzero(similarity[node] > 0.0):
            neighbor = int(neighbor)
            if neighbor not in seen:
                seen.add(neighbor)
                stack.append(neighbor)
    return len(seen) != n


def _close_agreement(first, second):
    first_values = {value: i for i, value in enumerate(np.unique(first))}
    second_values = {value: i for i, value in enumerate(np.unique(second))}
    table = np.zeros((len(first_values), len(second_values)), dtype=float)
    for a, b in zip(first, second):
        table[first_values[a], second_values[b]] += 1.0
    rows, columns = linear_sum_assignment(-table)
    return float(np.sum(table[rows, columns])) / len(first)


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "labels" not in solution:
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        n = similarity.shape[0]
        k = int(problem["n_clusters"])
        raw_labels = solution["labels"]
        if type(raw_labels) is not np.ndarray and not isinstance(raw_labels, (list, tuple)):
            return False
        if len(raw_labels) != n or n == 0 or k < 1:
            return False
        labels = []
        for value in raw_labels:
            if not isinstance(value, Real) or not np.isfinite(value) or float(value) != int(value) or int(value) < 0:
                return False
            labels.append(int(value))
        labels = np.asarray(labels, dtype=int)
        required = n if n <= k else k
        if len(np.unique(labels)) != required:
            return False
        if n <= k or k == 1:
            return True

        similarity = np.clip((similarity + similarity.T) / 2.0, 0.0, 1.0)
        np.fill_diagonal(similarity, 0.0)
        off_diagonal = similarity[np.triu_indices(n, 1)]
        disconnected = _disconnected(similarity)
        distance = np.sqrt(np.maximum(0.0, 1.0 - similarity))
        np.fill_diagonal(distance, 0.0)
        try:
            degree = np.sum(similarity, axis=1)
            inverse_sqrt = np.zeros(n)
            np.divide(1.0, np.sqrt(degree), out=inverse_sqrt, where=degree > 0.0)
            normalized_adjacency = similarity * inverse_sqrt[:, None] * inverse_sqrt[None, :]
            laplacian = np.eye(n) - normalized_adjacency
            eigenvalues, eigenvectors = np.linalg.eigh(laplacian)
            embedding = eigenvectors[:, :k]
            norms = np.linalg.norm(embedding, axis=1)
            normalized_embedding = np.divide(embedding, norms[:, None], out=np.zeros_like(embedding), where=norms[:, None] > 0.0)
            reference_labels = _farthest_first_labels(normalized_embedding, k)
            eigengap = float(eigenvalues[k] - eigenvalues[k - 1]) if k < n else 0.0
            weak = bool(np.std(off_diagonal) < 1e-3 or eigengap < 0.01 or disconnected)
        except Exception:
            weak = bool(np.std(off_diagonal) < 1e-3 or disconnected)
            thresholds = (0.02, 0.50, -0.02, -0.02) if weak else (0.05, 0.60, 0.06, 0.04)
            _, signal_count = _signals(similarity, distance, labels, thresholds)
            return bool(not weak and signal_count >= 3)

        shortcut_patterns = []
        exact_argmax = False
        for start in range(n - k + 1):
            pattern = np.argmax(eigenvectors[:, start:start + k], axis=1)
            if _same_partition(labels, pattern):
                exact_argmax = True
                break
            shortcut_patterns.append(pattern)
        if exact_argmax:
            return False
        shortcut_patterns.extend([
            np.arange(n) % k,
            np.minimum(np.arange(n) * k // n, k - 1),
            np.argmax(similarity[:, :k], axis=1),
        ])
        close_shortcut = any(len(np.unique(pattern)) == k and _close_agreement(labels, pattern) >= 0.90 for pattern in shortcut_patterns)

        if weak:
            thresholds = (0.02, 0.50, -0.02, -0.02)
            agreement_threshold, agreement_slack, cut_slack, silhouette_slack = 0.50, 0.20, 0.35, 0.20
        else:
            thresholds = (0.05, 0.60, 0.06, 0.04)
            agreement_threshold, agreement_slack, cut_slack, silhouette_slack = 0.65, 0.10, 0.18, 0.10
        _, signal_count = _signals(similarity, distance, labels, thresholds)

        try:
            ari = float(adjusted_rand_score(reference_labels, labels))
            nmi = float(normalized_mutual_info_score(reference_labels, labels))
            candidate_cut = _ncut(similarity, labels)
            reference_cut = _ncut(similarity, reference_labels)
            candidate_silhouette = _silhouette(distance, labels)
            reference_silhouette = _silhouette(distance, reference_labels)
            if not np.isfinite(candidate_cut) or not np.isfinite(reference_cut):
                return False
            full_agreement = _same_partition(labels, reference_labels)
            agreement = full_agreement or ari >= agreement_threshold or nmi >= agreement_threshold or candidate_cut <= reference_cut + agreement_slack
            if close_shortcut:
                agreement = full_agreement and signal_count >= 2
            floors = candidate_cut <= reference_cut + cut_slack and candidate_silhouette >= reference_silhouette - silhouette_slack
            return bool(agreement and signal_count >= 1 and floors)
        except Exception:
            return bool(not weak and signal_count >= 3)
    except Exception:
        return False
