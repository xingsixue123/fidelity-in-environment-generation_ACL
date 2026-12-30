"""Self-contained validator for spectral_clustering."""
from sklearn.cluster import SpectralClustering
import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def _cut(S, labels, k):
    degree = S.sum(axis=1)
    value = 0.
    for c in range(k):
        mask = labels == c
        volume = degree[mask].sum()
        if volume > 0:
            value += S[np.ix_(mask, ~mask)].sum() / volume
    return value


def is_solution(problem, solution) -> bool:
    try:
        S = _real(problem['similarity_matrix'])
        n = len(S)
        k = min(int(problem['n_clusters']), n)
        labels = _indices(solution['labels'], (n,))
        if 'n_clusters' in solution:
            count = _indices(solution['n_clusters'], ())
            if int(count) != int(problem['n_clusters']):
                return False
        # Names of clusters are arbitrary, including nonconsecutive integers.
        unique, labels = np.unique(labels, return_inverse=True)
        if len(unique) != k:
            return False
        if k <= 1 or k == n:
            return True
        expected = SpectralClustering(n_clusters=k, affinity='precomputed',
                                      assign_labels='kmeans', random_state=42).fit_predict(S)
        S = S.copy()
        np.fill_diagonal(S, 0)
        baseline = _cut(S, expected, k)
        score = _cut(S, labels, k)
        return bool(np.isfinite(score) and score <= baseline + 1e-6 * max(1., baseline))
    except Exception:
        return False
