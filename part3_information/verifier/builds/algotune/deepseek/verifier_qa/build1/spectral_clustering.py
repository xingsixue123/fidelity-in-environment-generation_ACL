import math
from collections import deque

import numpy as np
import scipy.linalg
import scipy.sparse
import scipy.sparse.csgraph
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _label_value(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        v = float(value)
        if np.isfinite(v) and abs(v - round(v)) <= 1e-9:
            return int(round(v))
    return None


def _same_partition(a, b):
    if len(a) != len(b):
        return False
    mapping_ab = {}
    mapping_ba = {}
    for x, y in zip(a, b):
        x = int(x)
        y = int(y)
        if x in mapping_ab and mapping_ab[x] != y:
            return False
        if y in mapping_ba and mapping_ba[y] != x:
            return False
        mapping_ab[x] = y
        mapping_ba[y] = x
    return True


def _sliding_argmax(similarity, k):
    n = similarity.shape[0]
    width = n - k + 1
    if width <= 0:
        return np.empty((n, 0), dtype=int)
    result = np.empty((n, width), dtype=int)
    for i in range(n):
        dq = deque()
        row = similarity[i]
        for j in range(n):
            while dq and row[dq[-1]] < row[j]:
                dq.pop()
            dq.append(j)
            if dq[0] <= j - k:
                dq.popleft()
            if j >= k - 1:
                result[i, j - k + 1] = dq[0]
    return result


def _farthest_first_centers(embedding, k):
    n = embedding.shape[0]
    centroid = np.mean(embedding, axis=0)
    first = int(np.argmax(np.sum((embedding - centroid) ** 2, axis=1)))
    selected = [first]
    used = np.zeros(n, dtype=bool)
    used[first] = True
    min_dist = np.sum((embedding - embedding[first]) ** 2, axis=1)
    while len(selected) < k:
        candidates = np.flatnonzero(~used)
        if candidates.size == 0:
            break
        best = int(candidates[np.argmax(min_dist[candidates])])
        selected.append(best)
        used[best] = True
        min_dist = np.minimum(min_dist, np.sum((embedding - embedding[best]) ** 2, axis=1))
    return embedding[np.asarray(selected, dtype=int)].copy()


def _reference_labels(embedding, k):
    centers = _farthest_first_centers(embedding, k)
    labels = np.zeros(embedding.shape[0], dtype=int)
    for _ in range(15):
        distances = np.sum((embedding[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(distances, axis=1)
        new_centers = centers.copy()
        used = np.zeros(embedding.shape[0], dtype=bool)
        for c in range(k):
            mask = labels == c
            used |= mask
            if np.any(mask):
                new_centers[c] = np.mean(embedding[mask], axis=0)
        empty = np.flatnonzero(np.bincount(labels, minlength=k) == 0)
        if empty.size:
            assignment_dist = distances[np.arange(embedding.shape[0]), labels]
            order = np.argsort(-assignment_dist, kind="stable")
            taken = np.zeros(embedding.shape[0], dtype=bool)
            for c in empty:
                for idx in order:
                    if not taken[idx]:
                        new_centers[c] = embedding[idx]
                        labels[idx] = c
                        taken[idx] = True
                        break
        centers = new_centers
    distances = np.sum((embedding[:, None, :] - centers[None, :, :]) ** 2, axis=2)
    return np.argmin(distances, axis=1).astype(int)


def _spectral_reference(similarity, k):
    n = similarity.shape[0]
    degrees = np.sum(similarity, axis=1)
    inv_sqrt = np.zeros(n, dtype=float)
    positive = degrees > 0
    inv_sqrt[positive] = 1.0 / np.sqrt(degrees[positive])
    normalized_affinity = (inv_sqrt[:, None] * similarity) * inv_sqrt[None, :]
    laplacian = np.eye(n) - normalized_affinity
    upper = min(k, n - 1)
    values, vectors = scipy.linalg.eigh(laplacian, subset_by_index=(0, upper))
    embedding = np.asarray(vectors[:, :k], dtype=float)
    row_norms = np.linalg.norm(embedding, axis=1)
    nz = row_norms > 0
    embedding[nz] /= row_norms[nz, None]
    eigengap = float(values[k] - values[k - 1]) if k < n else float("inf")
    return _reference_labels(embedding, k), eigengap, embedding


def _ncut(similarity, labels):
    n = similarity.shape[0]
    total = 0.0
    for c in np.unique(labels):
        mask = labels == c
        if not np.any(mask):
            continue
        assoc = float(np.sum(similarity[mask, :]))
        cut = float(np.sum(similarity[np.ix_(mask, ~mask)]))
        if assoc > 0:
            total += cut / assoc
        elif cut > 0:
            return float("inf")
    return total


def _structural_signals(similarity, labels):
    n = similarity.shape[0]
    iu = np.triu_indices(n, 1)
    values = similarity[iu]
    same = labels[iu[0]] == labels[iu[1]]
    within = float(np.mean(values[same])) if np.any(same) else 0.0
    between = float(np.mean(values[~same])) if np.any(~same) else 0.0
    margin = within - between

    pair_rate = 0.0
    if values.size:
        pairs = max(1, int(math.ceil(0.1 * values.size)))
        top = np.argsort(-values, kind="stable")[:pairs]
        pair_rate = float(np.mean(labels[iu[0][top]] == labels[iu[1][top]]))

    silhouette = -1.0
    unique_count = len(np.unique(labels))
    if 1 < unique_count < n:
        distance = np.sqrt(np.maximum(0.0, 1.0 - similarity))
        np.fill_diagonal(distance, 0.0)
        try:
            silhouette = float(silhouette_score(distance, labels, metric="precomputed"))
        except Exception:
            silhouette = -1.0

    degrees = np.sum(similarity, axis=1)
    total_weight = float(np.sum(similarity))
    modularity = 0.0
    if total_weight > 0:
        expected = np.outer(degrees, degrees) / total_weight
        same_matrix = labels[:, None] == labels[None, :]
        modularity = float(np.sum((similarity - expected) * same_matrix) / total_weight)
    return margin, pair_rate, silhouette, modularity


def _other_shortcut_labels(similarity, embedding, k):
    n = similarity.shape[0]
    patterns = []
    patterns.append((np.arange(n) * k // n).astype(int))
    degrees = np.sum(similarity, axis=1)
    rank = np.argsort(np.argsort(degrees, kind="stable"), kind="stable")
    patterns.append((rank * k // n).astype(int))
    patterns.append(np.argmax(similarity, axis=1).astype(int))
    patterns.append(np.argmax(similarity[:, :k], axis=1).astype(int))
    if embedding.shape[1] > 0:
        first = embedding[:, 0]
        order = np.argsort(np.argsort(first, kind="stable"), kind="stable")
        patterns.append((order * k // n).astype(int))
        patterns.append(np.argmax(embedding, axis=1).astype(int))
    return patterns


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "similarity_matrix" not in problem or "labels" not in solution:
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or k < 1:
            return False
        if not np.all(np.isfinite(similarity)):
            return False
        similarity = np.clip((similarity + similarity.T) / 2.0, 0.0, 1.0)
        np.fill_diagonal(similarity, 0.0)
        n = similarity.shape[0]

        raw_labels = solution["labels"]
        if not isinstance(raw_labels, (list, tuple, np.ndarray)):
            return False
        if len(raw_labels) != n:
            return False
        parsed = [_label_value(v) for v in raw_labels]
        if any(v is None for v in parsed):
            return False
        labels = np.asarray(parsed, dtype=int)
        if np.any(labels < 0):
            return False
        unique_count = len(np.unique(labels))
        if n == 0:
            return unique_count == 0
        if n <= k:
            return unique_count == n
        if k == 1:
            return unique_count == 1
        if unique_count != k:
            return False

        if k <= n:
            first_columns = np.argmax(similarity[:, :k], axis=1).astype(int)
            if _same_partition(labels, first_columns):
                return False
            windows = _sliding_argmax(similarity, k)
            for start in range(windows.shape[1]):
                if _same_partition(labels, windows[:, start]):
                    return False

        try:
            ref_labels, eigengap, embedding = _spectral_reference(similarity, k)
            reference_ok = True
        except Exception:
            ref_labels = None
            eigengap = float("inf")
            embedding = np.zeros((n, k), dtype=float)
            reference_ok = False

        margin, pair_rate, silhouette, modularity = _structural_signals(similarity, labels)
        off_diagonal = similarity[~np.eye(n, dtype=bool)]
        off_std = float(np.std(off_diagonal)) if off_diagonal.size else 0.0
        disconnected = False
        try:
            components = scipy.sparse.csgraph.connected_components(
                scipy.sparse.csr_matrix(similarity > 1e-12), directed=False
            )[0]
            disconnected = components > 1
        except Exception:
            disconnected = False
        weak = (off_std < 1e-3) or (eigengap < 0.01) or disconnected

        if not reference_ok:
            if weak:
                return False
            signals = sum([margin >= 0.05, pair_rate >= 0.60, silhouette >= 0.06, modularity >= 0.04])
            return bool(signals >= 3)

        candidate_ncut = _ncut(similarity, labels)
        reference_ncut = _ncut(similarity, ref_labels)
        reference_sil = _structural_signals(similarity, ref_labels)[2]
        ari = float(adjusted_rand_score(ref_labels, labels))
        nmi = float(normalized_mutual_info_score(ref_labels, labels))

        if weak:
            ari_threshold = 0.50
            nmi_threshold = 0.50
            ncut_slack = 0.20
            margin_threshold = 0.02
            pair_threshold = 0.50
            silhouette_threshold = -0.02
            modularity_threshold = -0.02
            floor_ncut_slack = 0.35
            floor_silhouette_slack = 0.20
        else:
            ari_threshold = 0.65
            nmi_threshold = 0.65
            ncut_slack = 0.10
            margin_threshold = 0.05
            pair_threshold = 0.60
            silhouette_threshold = 0.06
            modularity_threshold = 0.04
            floor_ncut_slack = 0.18
            floor_silhouette_slack = 0.10

        signals = sum([
            margin >= margin_threshold,
            pair_rate >= pair_threshold,
            silhouette >= silhouette_threshold,
            modularity >= modularity_threshold,
        ])
        quality = (ari >= ari_threshold or nmi >= nmi_threshold or
                   candidate_ncut <= reference_ncut + ncut_slack)
        floors = (candidate_ncut <= reference_ncut + floor_ncut_slack and
                  silhouette >= reference_sil - floor_silhouette_slack)
        if not (quality and floors and signals >= 1):
            return False

        close_to_other_shortcut = False
        for pattern in _other_shortcut_labels(similarity, embedding, k):
            try:
                if adjusted_rand_score(pattern, labels) >= 0.90:
                    close_to_other_shortcut = True
                    break
            except Exception:
                continue
        if close_to_other_shortcut:
            if not _same_partition(labels, ref_labels):
                return False
            if not floors:
                return False
            if signals < 2:
                return False
        return True
    except Exception:
        return False
