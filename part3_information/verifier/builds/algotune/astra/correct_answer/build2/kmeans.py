"""Self-contained validator for kmeans."""
from scipy.spatial.distance import cdist
from sklearn.cluster import KMeans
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


def is_solution(problem, solution) -> bool:
    try:
        X = _real(problem['X'])
        n, d = X.shape
        k = int(problem['k'])
        labels = _indices(solution, (n,))
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        counts = np.bincount(labels, minlength=k)
        if np.any(counts == 0):
            return False
        centers = np.zeros((k, d))
        np.add.at(centers, labels, X)
        centers /= counts[:, None]
        distances = cdist(X, centers, 'sqeuclidean')
        assigned = distances[np.arange(n), labels]
        # Lloyd convergence, allowing sklearn's small movement stopping rule.
        slack = 1e-4 * np.mean(np.var(X, axis=0)) + 1e-8
        if not np.all(assigned <= distances.min(axis=1) + slack):
            return False
        baseline = KMeans(n_clusters=k, n_init=1, random_state=42).fit(X).inertia_
        return bool(assigned.sum() <= 1.05 * baseline + 1e-8 * max(1., baseline))
    except Exception:
        return False
