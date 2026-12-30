"""Standalone solution validator for spectral_clustering."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


from sklearn.cluster import SpectralClustering, KMeans
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
from scipy.linalg import eigh


def _validate(problem, solution):
    W = _array(problem['similarity_matrix']).copy()
    n, k = len(W), min(int(problem['n_clusters']), len(W))
    lab = _indices(solution['labels'], (n,), max(1, k))
    if 'n_clusters' in solution and float(_array(solution['n_clusters'], ())) != k:
        return False
    if len(np.unique(lab)) != k:
        return False
    if n <= k or k <= 1:
        return True
    ref = SpectralClustering(n_clusters=k, affinity='precomputed', assign_labels='kmeans', random_state=42).fit_predict(W)
    ari = adjusted_rand_score(ref, lab)
    nmi = normalized_mutual_info_score(ref, lab)
    np.fill_diagonal(W, 0.)
    degree = W.sum(axis=1)
    inv = 1/np.sqrt(np.maximum(degree, 1e-12))
    L = np.eye(n) - W*inv[:, None]*inv[None, :]
    _, V = eigh(L, subset_by_index=(0, k-1))
    V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-15)
    def distortion(labels):
        return sum(np.sum((V[labels == j] - V[labels == j].mean(axis=0))**2) for j in np.unique(labels))
    baseline = KMeans(n_clusters=k, n_init=10, random_state=42).fit(V)
    err = distortion(lab)
    return (ari >= 0.8 or nmi >= 0.8 or err <= 1.25*baseline.inertia_ + 1e-8)
