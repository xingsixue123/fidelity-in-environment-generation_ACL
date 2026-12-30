"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


from scipy.linalg import eigh
from sklearn.cluster import KMeans, SpectralClustering


def _check(problem, solution):
    W = _real(problem['similarity_matrix'])
    n, k = len(W), min(problem['n_clusters'], len(W))
    labels = _ints(solution['labels'], (n,))
    if 'n_clusters' in solution:
        stated = _ints(solution['n_clusters'], ())
        if stated != problem['n_clusters']:
            return False
    if np.any(labels < 0) or len(np.unique(labels)) != k:
        return False
    if n == 0 or k in (1, n):
        return True
    _, labels = np.unique(labels, return_inverse=True)
    S = W.copy()
    np.fill_diagonal(S, 0)
    degree = S.sum(1)
    inv = 1 / np.sqrt(np.maximum(degree, 1e-12))
    L = np.eye(n) - S * inv[:, None] * inv[None, :]
    _, U = eigh(L, subset_by_index=[0, k-1])
    U /= np.maximum(np.linalg.norm(U, axis=1, keepdims=True), 1e-15)
    centers = np.vstack([U[labels == j].mean(0) for j in range(k)])
    cost = np.sum((U - centers[labels])**2)
    baseline = KMeans(n_clusters=k, n_init=10, random_state=42).fit(U).inertia_
    # Spectral rounding is nonunique; allow different good clusterings.
    if cost <= 2.0 * baseline + 0.02 * n:
        return True
    # sklearn's degree-rescaled embedding can differ from row normalization,
    # particularly on small disconnected graphs. Accept its canonical partition too.
    reference = SpectralClustering(n_clusters=k, affinity='precomputed',
                                   assign_labels='kmeans', random_state=42).fit_predict(W)
    return (len(np.unique(reference)) == k and
            all(len(np.unique(reference[labels == j])) == 1 for j in range(k)))
