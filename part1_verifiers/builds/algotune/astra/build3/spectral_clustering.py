"""Self-contained validator for spectral_clustering."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

from sklearn.cluster import SpectralClustering


def _cut_score(affinity, labels, k):
    weights = affinity.copy()
    np.fill_diagonal(weights, 0)
    degrees = weights.sum(axis=1)
    score = 0.0
    for cluster in range(k):
        mask = labels == cluster
        volume = degrees[mask].sum()
        cut = weights[mask][:, ~mask].sum()
        if volume > 0:
            score += cut / volume
    return score


def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    a = np.asarray(problem["similarity_matrix"], dtype=float)
    n = len(a)
    k = int(problem["n_clusters"])
    labels = _integers(solution["labels"], (n,))
    unique, labels = np.unique(labels, return_inverse=True)
    if len(unique) != k:
        return False
    if "n_clusters" in solution and int(_integers(solution["n_clusters"], ())) != k:
        return False
    if k == 1 or k == n:
        return True
    reference = SpectralClustering(n_clusters=k, affinity="precomputed",
                                   assign_labels="kmeans", random_state=42).fit_predict(a)
    # No true_labels are generated. Use the normalized-cut objective of the supplied graph.
    score = _cut_score(a, labels, k)
    optimum = _cut_score(a, reference, k)
    return score <= optimum + 1e-6 * max(1.0, optimum)


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

