"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from sklearn.cluster import SpectralClustering
from sklearn.manifold import spectral_embedding


def _normalized_cut(a, labels, k):
    degree = a.sum(axis=1)
    score = 0.0
    for c in range(k):
        members = labels == c
        volume = degree[members].sum()
        if volume > 0:
            score += a[np.ix_(members, ~members)].sum() / volume
    return score


def _embedding_cost(embedding, labels):
    cost = 0.0
    for c in np.unique(labels):
        points = embedding[labels == c]
        cost += np.sum((points - points.mean(axis=0))**2)
    return cost


def is_solution(problem, solution) -> bool:
    try:
        a = _array(problem["similarity_matrix"])
        n, k = len(a), int(problem["n_clusters"])
        raw = _indices(solution["labels"], (n,))
        if "n_clusters" in solution and int(_indices(solution["n_clusters"], ())) != k:
            return False
        _, labels = np.unique(raw, return_inverse=True)
        if len(np.unique(labels)) != min(n, k):
            return False
        if k >= n:
            return True
        reference = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                       random_state=42).fit_predict(a)
        weights = a.copy()
        np.fill_diagonal(weights, 0)
        actual = _normalized_cut(weights, labels, k)
        optimum = _normalized_cut(weights, reference, k)
        if not np.isfinite(actual) or actual > 1.05 * optimum + 1e-10:
            return False
        # Disconnected components and fully uniform affinities have no unique
        # spectral basis; every zero-cut partition or uniform-graph partition
        # is equally legitimate when it has the requested number of clusters.
        off_diagonal = weights[~np.eye(n, dtype=bool)]
        if actual == 0.0 or (off_diagonal.size and np.all(off_diagonal == off_diagonal[0])):
            return True
        # Cut scores alone barely distinguish partitions of dense, weak graphs.
        # Check the defining spectral embedding as well, without fixing label IDs.
        embedding = spectral_embedding(a, n_components=k, random_state=42, drop_first=False)
        error = _embedding_cost(embedding, labels)
        baseline = _embedding_cost(embedding, reference)
        return bool(np.isfinite(error) and error <= 1.05 * baseline + 1e-10)
    except Exception:
        return False
