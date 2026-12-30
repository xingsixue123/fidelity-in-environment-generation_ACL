"""Standalone solution validator for spectral_clustering."""
import numpy as np


def _data(value, strings=False, none=False, depth=0):
    """Admit materialized builtin data only, without invoking user protocols."""
    if depth > 64:
        raise ValueError("Nested or cyclic data")
    t = type(value)
    if t is np.ndarray:
        if value.dtype.kind in "biufc" or (strings and value.dtype.kind in "US"):
            return value
        if value.dtype.kind == "O":
            return _data(value.tolist(), strings, none, depth + 1)
        raise ValueError("Unsupported array dtype")
    if t in (list, tuple):
        return [_data(v, strings, none, depth + 1) for v in value]
    if t in (bool, int, float, complex):
        return value
    if isinstance(value, np.generic) and t.__module__ == "numpy" and value.dtype.kind in "biufc":
        return value
    if strings and t is str:
        return value
    if none and value is None:
        return value
    raise ValueError("Not materialized numeric data")


def _array(value, shape=None, *, complex_ok=False, finite=True):
    raw = np.asarray(_data(value, strings=complex_ok))
    if not complex_ok and raw.dtype.kind not in "biuf":
        raise ValueError("Expected real numbers")
    a = np.array(raw, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite answer")
    return a


def _ints(value, shape=None, *, integral_floats=False):
    clean = _data(value)
    allowed = "iuf" if integral_floats else "iu"
    def valid_types(v):
        if type(v) is list:
            return all(valid_types(item) for item in v)
        if type(v) is np.ndarray:
            return v.dtype.kind in allowed or v.size == 0
        if type(v) is int or (integral_floats and type(v) is float):
            return True
        return isinstance(v, np.generic) and v.dtype.kind in allowed
    if not valid_types(clean):
        raise ValueError("Expected integer indices, without booleans")
    a = np.asarray(clean)
    if a.size == 0 and type(value) in (list, tuple):
        a = a.astype(np.int64)
    if a.dtype.kind not in ("iuf" if integral_floats else "iu"):
        raise ValueError("Expected integer indices")
    if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(a < -(2**63)) or np.any(a >= 2**63):
        raise ValueError("Index overflow")
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong index shape")
    return a.astype(np.int64)


def _dict(value):
    if type(value) is not dict or any(type(k) is not str for k in value):
        raise ValueError("Expected a plain string-keyed dictionary")
    return value

from scipy.linalg import eigh
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _same_partition(a, b):
    if len(np.unique(a)) != len(np.unique(b)):
        return False
    return len(np.unique(np.column_stack((a, b)), axis=0)) == len(np.unique(a))


def _agreement(a, b):
    return adjusted_rand_score(a, b), normalized_mutual_info_score(a, b)


def _spectral_reference(S, k):
    degree = S.sum(axis=1)
    inv = np.zeros_like(degree)
    np.divide(1, np.sqrt(degree), out=inv, where=degree > 0)
    # Top eigenvectors of normalized adjacency are the bottom eigenvectors
    # of I - D^(-1/2) S D^(-1/2), the normalized Laplacian.
    values, vectors = eigh(S * inv[:, None] * inv[None, :], subset_by_index=(len(S)-k-1, len(S)-1))
    gap = float(values[1] - values[0])
    embedding = vectors[:, -k:]
    norm = np.linalg.norm(embedding, axis=1, keepdims=True)
    embedding = np.divide(embedding, norm, out=np.zeros_like(embedding), where=norm > 0)
    chosen = [0]
    nearest = np.sum((embedding - embedding[0])**2, axis=1)
    for _ in range(1, k):
        nearest[chosen] = -1
        index = int(np.argmax(nearest))
        chosen.append(index)
        nearest = np.minimum(nearest, np.sum((embedding - embedding[index])**2, axis=1))
    centers = embedding[chosen].copy()
    labels = np.zeros(len(S), dtype=int)
    for _ in range(15):
        distances = np.sum((embedding[:, None, :] - centers[None, :, :])**2, axis=2)
        labels = np.argmin(distances, axis=1)
        counts = np.bincount(labels, minlength=k)
        for empty in np.flatnonzero(counts == 0):
            errors = distances[np.arange(len(S)), labels].copy()
            errors[counts[labels] <= 1] = -np.inf
            index = int(np.argmax(errors))
            counts[labels[index]] -= 1
            labels[index] = empty
            counts[empty] += 1
        centers = np.array([embedding[labels == cluster].mean(axis=0) for cluster in range(k)])
    return labels, gap


def _quality(S, D, degree, labels, pairs, top):
    i, j = pairs
    same = labels[i] == labels[j]
    weights = S[i, j]
    margin = (weights[same].mean() if np.any(same) else 0.0) - (weights[~same].mean() if np.any(~same) else 0.0)
    pair_rate = float(np.mean(same[top]))
    silhouette = float(silhouette_score(D, labels, metric='precomputed'))
    ncut, modularity = 0.0, 0.0
    total = degree.sum()
    for group in np.unique(labels):
        mask = labels == group
        volume = degree[mask].sum()
        inside = S[np.ix_(mask, mask)].sum()
        if volume > 0:
            ncut += (volume - inside)/volume
        if total > 0:
            modularity += inside/total - (volume/total)**2
    return float(ncut), silhouette, float(margin), pair_rate, float(modularity)


def _shortcut_close(S, labels, k):
    n = len(S)
    order = np.argsort(S.sum(axis=1), kind='stable')
    degree_bins = np.empty(n, dtype=int)
    degree_bins[order] = np.arange(n)*k//n
    patterns = [np.arange(n) % k, np.arange(n)*k//n,
                degree_bins, np.argmax(S, axis=1) % k]
    return any(max(_agreement(labels, pattern)) >= 0.9 for pattern in patterns)


def is_solution(problem, solution) -> bool:
    try:
        raw = np.asarray(problem['similarity_matrix'], dtype=float)
        n, k = len(raw), problem['n_clusters']
        labels = _ints(_dict(solution)['labels'], (n,), integral_floats=True)
        if np.any(labels < 0) or k < 1 or len(np.unique(labels)) != min(n, k):
            return False
        if n <= k or k == 1:
            return True
        S = np.clip((raw + raw.T)/2, 0, 1)
        np.fill_diagonal(S, 0)
        if not np.all(np.isfinite(S)):
            return False
        # Check both the supplied similarity (with self-similarity) and the
        # zero-diagonal graph. Label names do not affect these comparisons.
        for matrix in (raw, S):
            for start in range(n-k+1):
                pattern = np.argmax(matrix[:, start:start+k], axis=1)
                if _same_partition(labels, pattern):
                    return False
        pairs = np.triu_indices(n, 1)
        weights = S[pairs]
        top = np.argsort(-weights, kind='stable')[:max(1, int(np.ceil(0.1*len(weights))))]
        degree = S.sum(axis=1)
        D = np.sqrt(np.maximum(0, 1-S))
        np.fill_diagonal(D, 0)
        disconnected = connected_components(csr_matrix(S), directed=False, return_labels=False) > 1
        weak = bool(np.std(weights) < 1e-3 or disconnected)
        reference = None
        try:
            reference, gap = _spectral_reference(S, k)
            weak = weak or gap < 0.01
        except Exception:
            pass
        ncut, sil, margin, rate, modularity = _quality(S, D, degree, labels, pairs, top)
        signals = [margin >= (0.02 if weak else 0.05), rate >= (0.50 if weak else 0.60),
                   sil >= (-0.02 if weak else 0.06), modularity >= (-0.02 if weak else 0.04)]
        close = _shortcut_close(S, labels, k)
        if reference is None:
            return bool(not weak and not close and sum(signals) >= 3)
        ref_ncut, ref_sil, _, _, _ = _quality(S, D, degree, reference, pairs, top)
        floors = ncut <= ref_ncut + (0.35 if weak else 0.18) and sil >= ref_sil - (0.20 if weak else 0.10)
        if not floors:
            return False
        ari, nmi = _agreement(labels, reference)
        if close:
            return bool(_same_partition(labels, reference) and sum(signals) >= 2)
        agrees = ari >= (0.50 if weak else 0.65) or nmi >= (0.50 if weak else 0.65)
        cut_ok = ncut <= ref_ncut + (0.20 if weak else 0.10)
        return bool((agrees or cut_ok) and any(signals))
    except Exception:
        return False
