"""Standalone validator; see DECISIONS.md for the acceptance policy."""
import numpy as np

_NUMERIC_TYPES = tuple(np.dtype(code).type for code in (
    'bool', 'int8', 'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32',
    'uint64', 'float16', 'float32', 'float64', 'longdouble',
    'complex64', 'complex128', 'clongdouble'))


def _plain(value, active=None):
    """Permit materialized data only; never call user conversion protocols."""
    t = type(value)
    if any(t is cls for cls in (int, float, complex, bool, str, bytes, type(None), np.str_)):
        return True
    if any(t is cls for cls in _NUMERIC_TYPES):
        return True
    if t is np.ndarray and value.dtype.kind in "biufcUS":
        return True
    if not any(t is cls for cls in (list, tuple, dict, np.ndarray)):
        return False
    if active is None:
        active = set()
    if id(value) in active or len(active) > 64:
        return False
    active.add(id(value))
    try:
        if t is dict:
            return all(type(k) is str and _plain(v, active) for k, v in value.items())
        if t is np.ndarray:
            return value.dtype.kind == "O" and all(_plain(v, active) for v in value.flat)
        return all(_plain(v, active) for v in value)
    finally:
        active.remove(id(value))


def _array(value, complex_ok=False, finite=True):
    a = np.asarray(value)
    allowed = "biufcUS" if complex_ok else "biuf"
    if a.dtype.kind == "O":
        for v in a.flat:
            if type(v) in (int, float, bool) or (complex_ok and type(v) in (complex, str)):
                continue
            if type(v).__module__ == "numpy" and isinstance(v, (np.number, np.bool_)):
                if complex_ok or not np.iscomplexobj(v):
                    continue
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in allowed:
        raise ValueError("Invalid numeric dtype")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution):
            return False
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

from scipy.linalg import eigh
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def _reference(W, k):
    degree = W.sum(axis=1)
    inv = np.zeros(len(W))
    np.divide(1, np.sqrt(degree), out=inv, where=degree > 0)
    normalized = inv[:, None] * W * inv[None, :]
    # Largest eigenvectors of I-L, equivalently the smallest of normalized L.
    values, vectors = eigh(normalized, subset_by_index=(max(0, len(W) - k - 1), len(W) - 1))
    embedding = vectors[:, -k:]
    lengths = np.linalg.norm(embedding, axis=1, keepdims=True)
    embedding = embedding / np.maximum(lengths, 1e-15)
    centers = [0]
    nearest = np.sum((embedding - embedding[0]) ** 2, axis=1)
    for _ in range(1, k):
        nearest[centers] = -1
        next_center = int(np.argmax(nearest))
        centers.append(next_center)
        nearest = np.minimum(nearest, np.sum((embedding - embedding[next_center]) ** 2, axis=1))
    centroids = embedding[centers].copy()
    labels = np.zeros(len(W), dtype=int)
    for _ in range(15):
        distances = np.maximum(0, np.sum(embedding ** 2, axis=1)[:, None]
                               + np.sum(centroids ** 2, axis=1)[None, :] - 2 * embedding @ centroids.T)
        labels = np.argmin(distances, axis=1)
        # Deterministically repair empty clusters with the worst represented point.
        counts = np.bincount(labels, minlength=k)
        for empty in np.flatnonzero(counts == 0):
            error = distances[np.arange(len(W)), labels].copy()
            error[counts[labels] <= 1] = -1
            point = int(np.argmax(error))
            counts[labels[point]] -= 1
            labels[point] = empty
            counts[empty] += 1
        centroids = np.array([embedding[labels == j].mean(axis=0) for j in range(k)])
    gap = float(values[-k] - values[-k - 1]) if len(values) > k else 0.0
    return labels, gap


def _quality(W, labels, k, pair_rows, pair_cols, top):
    degree = W.sum(axis=1)
    total = degree.sum()
    same = labels[pair_rows] == labels[pair_cols]
    similarities = W[pair_rows, pair_cols]
    within = similarities[same].mean() if same.any() else 0.0
    between = similarities[~same].mean() if (~same).any() else 0.0
    margin = float(within - between)
    rate = float(same[top].mean()) if len(top) else 0.0
    distance = np.sqrt(np.maximum(0, 1 - W))
    np.fill_diagonal(distance, 0)
    sizes = np.bincount(labels, minlength=k)
    means = np.column_stack([distance[:, labels == j].sum(axis=1) / max(1, sizes[j]) for j in range(k)])
    own = means[np.arange(len(W)), labels] * sizes[labels] / np.maximum(1, sizes[labels] - 1)
    means[np.arange(len(W)), labels] = np.inf
    other = means.min(axis=1)
    silhouettes = (other - own) / np.maximum(np.maximum(other, own), 1e-15)
    silhouettes[sizes[labels] <= 1] = 0
    silhouette = float(silhouettes.mean())
    ncut, modularity = 0.0, 0.0
    for j in range(k):
        mask = labels == j
        volume = degree[mask].sum()
        internal = W[np.ix_(mask, mask)].sum()
        ncut += (volume - internal) / volume if volume > 0 else 0.0
        if total > 0:
            modularity += internal / total - (volume / total) ** 2
    return float(ncut), silhouette, margin, rate, float(modularity)


def _same_partition(labels, pattern, first):
    mapped = pattern[first]
    return len(np.unique(mapped)) == len(first) and np.array_equal(pattern, mapped[labels])


def _window_shortcut(S, labels, k, first):
    # Two block scans compute all sliding maxima in O(n^2), with first-index ties.
    n = len(S)
    columns = np.arange(n)
    left = np.empty((n, n), dtype=np.intp)
    right = np.empty((n, n), dtype=np.intp)
    rows = np.arange(n)
    for j in range(n):
        if j % k == 0:
            left[:, j] = j
        else:
            old = left[:, j - 1]
            left[:, j] = np.where(S[:, j] > S[rows, old], j, old)
    for j in range(n - 1, -1, -1):
        if j == n - 1 or (j + 1) % k == 0:
            right[:, j] = j
        else:
            old = right[:, j + 1]
            right[:, j] = np.where(S[:, j] >= S[rows, old], j, old)
    for start in range(n - k + 1):
        a, b = right[:, start], left[:, start + k - 1]
        va, vb = S[rows, a], S[rows, b]
        pattern = np.where((va > vb) | ((va == vb) & (a < b)), a, b) - start
        if _same_partition(labels, pattern, first):
            return True
    return False


def _check(problem, solution):
    S = _array(problem['similarity_matrix'])
    n = len(S)
    k = int(problem['n_clusters'])
    raw = np.asarray(solution['labels'])
    if S.shape != (n, n) or k < 1 or raw.shape != (n,):
        return False
    converted = []
    for value in raw:
        if type(value) is not int:
            numeric = _array(value)
            if numeric.shape != ():
                return False
        integer = int(value)
        if integer < 0 or value != integer:
            return False
        converted.append(integer)
    _, first, labels = np.unique(np.array(converted, dtype=object), return_index=True, return_inverse=True)
    if len(first) != min(n, k):
        return False
    if n <= k or k == 1:
        return True
    S = np.clip((S + S.T) / 2, 0, 1)
    W = S.copy()
    np.fill_diagonal(W, 0)
    if _window_shortcut(S, labels, k, first) or _window_shortcut(W, labels, k, first):
        return False
    pair_rows, pair_cols = np.triu_indices(n, 1)
    pairs = W[pair_rows, pair_cols]
    count = max(1, int(np.ceil(0.1 * len(pairs))))
    top = np.argsort(-pairs, kind='stable')[:count]
    weak = np.std(pairs) < 1e-3 or connected_components(W, directed=False, return_labels=False) > 1
    reference = None
    try:
        reference, gap = _reference(W, k)
        weak = weak or gap < 0.01
    except Exception:
        pass
    quality = _quality(W, labels, k, pair_rows, pair_cols, top)
    ncut, silhouette, margin, rate, modularity = quality
    thresholds = (0.02, 0.50, -0.02, -0.02) if weak else (0.05, 0.60, 0.06, 0.04)
    signals = sum(value >= threshold for value, threshold in zip((margin, rate, silhouette, modularity), thresholds))
    index = np.arange(n)
    rank = np.empty(n, dtype=int)
    rank[np.argsort(W.sum(axis=1), kind='stable')] = index
    patterns = [index % k, index * k // n, rank * k // n,
                np.argmax(S, axis=1) % k,
                np.argmax(S[:, np.linspace(0, n - 1, k, dtype=int)], axis=1),
                np.argmin(S[:, :k], axis=1)]
    close_shortcut = any(adjusted_rand_score(labels, pattern) >= 0.8 or
                         normalized_mutual_info_score(labels, pattern) >= 0.8 for pattern in patterns)
    if reference is None:
        return not weak and signals >= 3 and not close_shortcut
    refcut, refsil, _, _, _ = _quality(W, reference, k, pair_rows, pair_cols, top)
    if ncut > refcut + (0.35 if weak else 0.18) or silhouette < refsil - (0.20 if weak else 0.10):
        return False
    ari = adjusted_rand_score(reference, labels)
    nmi = normalized_mutual_info_score(reference, labels)
    agreement = 0.50 if weak else 0.65
    if signals < 1 or not (ari >= agreement or nmi >= agreement or ncut <= refcut + (0.20 if weak else 0.10)):
        return False
    if close_shortcut:
        return (ari >= 1 - 1e-12 or nmi >= 1 - 1e-12) and signals >= 2
    return True
