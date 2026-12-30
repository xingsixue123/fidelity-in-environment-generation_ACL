import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _same_partition(first, second):
    if len(first) != len(second):
        return False
    first_map, second_map = {}, {}
    for a, b in zip(first, second):
        if a not in first_map:
            first_map[a] = len(first_map)
        if b not in second_map:
            second_map[b] = len(second_map)
        if first_map[a] != second_map[b]:
            return False
    return True


def _lloyd(embedding, k):
    centers = [embedding[0].copy()]
    chosen = {0}
    while len(centers) < k:
        distances = np.min(np.sum((embedding[:, None, :] - np.asarray(centers)[None, :, :]) ** 2, axis=2), axis=1)
        for index in chosen:
            distances[index] = -1
        index = int(np.argmax(distances))
        chosen.add(index)
        centers.append(embedding[index].copy())
        if len(chosen) >= len(embedding):
            break
    centers = np.asarray(centers)
    labels = np.zeros(len(embedding), dtype=int)
    for _ in range(15):
        distances = np.sum((embedding[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(distances, axis=1)
        for cluster in range(len(centers)):
            members = embedding[labels == cluster]
            if len(members):
                centers[cluster] = np.mean(members, axis=0)
            else:
                assigned_distances = np.min(distances, axis=1)
                centers[cluster] = embedding[int(np.argmax(assigned_distances))]
    return labels


def _reference(S, k):
    n = len(S)
    degrees = np.sum(S, axis=1)
    inverse_sqrt = np.zeros(n, dtype=float)
    positive = degrees > 1e-15
    inverse_sqrt[positive] = 1 / np.sqrt(degrees[positive])
    laplacian = np.eye(n) - inverse_sqrt[:, None] * S * inverse_sqrt[None, :]
    eigenvalues, eigenvectors = np.linalg.eigh((laplacian + laplacian.T) / 2)
    embedding = eigenvectors[:, :k]
    norms = np.linalg.norm(embedding, axis=1)
    nonzero = norms > 1e-15
    embedding = embedding.copy()
    embedding[nonzero] /= norms[nonzero, None]
    labels = _lloyd(embedding, k)
    if len(labels) != n or len(np.unique(labels)) != k:
        raise RuntimeError('Spectral reference failed')
    return labels, embedding, eigenvalues


def _ncut(S, labels):
    labels = np.asarray(labels)
    total = 0.0
    for label in np.unique(labels):
        members = labels == label
        association = float(np.sum(S[members, :]))
        if association > 0:
            total += float(np.sum(S[members, :][:, ~members])) / association
    return total


def _signals(S, labels):
    labels = np.asarray(labels)
    n = len(labels)
    within = labels[:, None] == labels[None, :]
    off_diagonal = ~np.eye(n, dtype=bool)
    within_off_diagonal = within & off_diagonal
    if np.any(within_off_diagonal) and np.any(~within):
        margin = float(np.mean(S[within_off_diagonal]) - np.mean(S[~within]))
    else:
        margin = float('nan')
    upper = S[np.triu_indices(n, 1)]
    upper_labels = within[np.triu_indices(n, 1)]
    if len(upper):
        threshold = np.quantile(upper, 0.9)
        selected = upper >= threshold
        pair_rate = float(np.mean(upper_labels[selected])) if np.any(selected) else float('nan')
    else:
        pair_rate = float('nan')
    if 1 < len(np.unique(labels)) < n:
        try:
            distance = np.sqrt(np.maximum(1 - S, 0))
            np.fill_diagonal(distance, 0)
            silhouette = float(silhouette_score(distance, labels, metric='precomputed'))
        except BaseException:
            silhouette = float('nan')
    else:
        silhouette = float('nan')
    degrees = np.sum(S, axis=1)
    total_weight = float(np.sum(degrees))
    if total_weight > 0:
        modularity_matrix = S - np.outer(degrees, degrees) / total_weight
        modularity = float(np.sum(modularity_matrix[within]) / total_weight)
    else:
        modularity = float('nan')
    return margin, pair_rate, silhouette, modularity


def _shortcut_status(labels, embedding, k):
    if embedding is None or embedding.shape[1] < k:
        return False, False
    direct = False
    near = False
    for start in range(embedding.shape[1] - k + 1):
        window = embedding[:, start:start + k]
        pattern = np.argmax(window, axis=1)
        same = _same_partition(labels, pattern)
        if same:
            direct = True
            if start == 0:
                return True, False
        elif adjusted_rand_score(labels, pattern) >= 0.9:
            near = True
        for label in np.unique(labels):
            vector = np.asarray(labels) == label
            if not np.any(vector):
                continue
            center = np.mean(embedding[vector], axis=0)
            norm = np.linalg.norm(center)
            if norm == 0:
                continue
            similarity = np.abs(window @ (center / norm))
            if np.mean(similarity) >= 0.995 and adjusted_rand_score(labels, pattern) >= 0.75:
                near = True
    return direct, near


def _check(problem, solution):
    if not isinstance(solution, dict) or 'labels' not in solution:
        return False
    raw = solution['labels']
    if not isinstance(raw, (list, tuple, np.ndarray)):
        return False
    values = np.asarray(raw, dtype=object)
    if values.ndim != 1:
        return False
    S = np.asarray(problem['similarity_matrix'], dtype=float)
    if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)):
        return False
    n = len(S)
    k = int(problem['n_clusters'])
    if len(values) != n or k < 1:
        return False
    labels = []
    for value in values:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
            return False
        number = float(value)
        if not np.isfinite(number) or number != np.floor(number) or number < 0:
            return False
        labels.append(int(number))
    labels = np.asarray(labels, dtype=int)
    required = n if n <= k else k
    if len(np.unique(labels)) != required:
        return False
    if n <= k:
        return True
    S = np.clip(S, 0, 1)
    S = (S + S.T) / 2
    np.fill_diagonal(S, 0)
    off_diagonal = S[~np.eye(n, dtype=bool)]
    disconnected = connected_components(csr_matrix(S > 0), directed=False, return_labels=False) > 1
    try:
        reference_labels, embedding, eigenvalues = _reference(S, k)
        reference_failed = False
    except BaseException:
        reference_labels, embedding, eigenvalues = None, None, None
        reference_failed = True
    eigengap = float(eigenvalues[k] - eigenvalues[k - 1]) if eigenvalues is not None and len(eigenvalues) > k else 0.0
    weak = bool(np.std(off_diagonal) < 1e-3 or eigengap < 0.01 or disconnected)
    candidate_signals = _signals(S, labels)
    if weak:
        thresholds = (0.02, 0.50, -0.02, -0.02)
    else:
        thresholds = (0.05, 0.60, 0.06, 0.04)
    passed = [np.isfinite(value) and value >= threshold for value, threshold in zip(candidate_signals, thresholds)]
    signal_count = sum(passed)
    if reference_failed:
        return bool(not weak and signal_count >= 3)
    reference_ncut = _ncut(S, reference_labels)
    candidate_ncut = _ncut(S, labels)
    if not np.isfinite(reference_ncut) or not np.isfinite(candidate_ncut):
        return False
    candidate_silhouette = candidate_signals[2]
    reference_silhouette = _signals(S, reference_labels)[2]
    ncut_floor = 0.35 if weak else 0.18
    silhouette_floor = 0.20 if weak else 0.10
    if candidate_ncut > reference_ncut + ncut_floor:
        return False
    if np.isfinite(reference_silhouette):
        if not np.isfinite(candidate_silhouette) or candidate_silhouette < reference_silhouette - silhouette_floor:
            return False
    direct_shortcut, near_shortcut = _shortcut_status(labels, embedding, k)
    if direct_shortcut:
        return False
    if near_shortcut:
        return bool(_same_partition(labels, reference_labels) and signal_count >= 2)
    ari = adjusted_rand_score(reference_labels, labels)
    nmi = normalized_mutual_info_score(reference_labels, labels)
    agreement = ari >= (0.50 if weak else 0.65) or nmi >= (0.50 if weak else 0.65)
    ncut_good = candidate_ncut <= reference_ncut + (0.20 if weak else 0.10)
    return bool((agreement or ncut_good) and signal_count >= 1)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
