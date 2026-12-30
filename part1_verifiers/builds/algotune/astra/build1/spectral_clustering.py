"""Solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

from sklearn.cluster import SpectralClustering


def _cut_score(weights, labels):
    degree = weights.sum(axis=1)
    score = 0.
    for label in np.unique(labels):
        mask = labels == label
        volume = float(degree[mask].sum())
        if volume > 0:
            cut = float(weights[np.ix_(mask,~mask)].sum())
            score += cut/volume
    return score


def is_solution(problem, solution) -> bool:
    try:
        affinity = _real(problem["similarity_matrix"])
        n = len(affinity)
        k = int(problem["n_clusters"])
        labels = _ints(solution["labels"])
        if labels.shape != (n,) or len(np.unique(labels)) != k:
            return False
        if "n_clusters" in solution:
            stated = _ints(solution["n_clusters"])
            if stated.shape != () or int(stated) != k:
                return False
        if k == 1 or k == n:
            return True
        # The actual generator omits true_labels. Compare normalized graph cuts.
        reference = SpectralClustering(n_clusters=k,affinity="precomputed",assign_labels="kmeans",random_state=42).fit_predict(affinity)
        weights = affinity.copy()
        np.fill_diagonal(weights,0)
        optimum = _cut_score(weights,reference)
        actual = _cut_score(weights,labels)
        return bool(actual <= optimum + 1e-7*max(1.,optimum))
    except Exception:
        return False
