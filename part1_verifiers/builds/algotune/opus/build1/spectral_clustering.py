"""Validator for spectral_clustering.

A solution is accepted iff it is a dict with "labels" (n_samples ints; any integer ids) such that the number of
distinct labels is between min(2, k) and k (k = n_clusters; an optional "n_clusters" entry must be an int equal to
k or to the number of distinct labels), and the clustering is a good spectral clustering, i.e. one of
  (a) it agrees with the reference (sklearn SpectralClustering, affinity="precomputed", random_state=42):
      adjusted Rand index >= 0.95;
  (b) [eigengap between the k-th and (k+1)-th eigenvalue of the normalised Laplacian > 1e-8] in the spectral
      embedding (k smallest eigenvectors of the normalised Laplacian scaled by D^-1/2, as sklearn) its k-means cost
      (within-cluster sum of squares) is <= 1.3 x that of the reference labels (+1e-9 of the total variance);
  (c) [no eigengap, e.g. more connected components than clusters, where the embedding is arbitrary] its normalised
      cut is <= 1.3 x that of the reference labels (+1e-9).
The normalised cut alone is NOT used otherwise: on graphs with weakly connected nodes, isolating the k-1
lowest-degree nodes has a lower normalised cut than the reference while being a useless clustering.
Legitimate variants (other seeds, eigensolvers, k-means settings) were measured at <= 1.07 x; sklearn's
"discretize"/"cluster_qr" label assignment at up to ~1.5 x; random labels at >= 2.4 x.
"""
import math
import numbers
import warnings

import numpy as np
import scipy.linalg
from scipy.sparse.csgraph import laplacian
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False


_ARI_OK = 0.95
_RATIO = 1.3
_GAP = 1e-8


def _kmeans_cost(E, labels):
    _, inv = np.unique(labels, return_inverse=True)
    kk = int(inv.max()) + 1
    counts = np.bincount(inv, minlength=kk).astype(np.float64)
    sums = np.zeros((kk, E.shape[1]))
    np.add.at(sums, inv, E)
    C = sums / counts[:, None]
    diff = E - C[inv]
    return float(np.einsum("ij,ij->", diff, diff))


def _ncut(W, labels):
    _, inv = np.unique(labels, return_inverse=True)
    kk = int(inv.max()) + 1
    H = np.zeros((W.shape[0], kk))
    H[np.arange(W.shape[0]), inv] = 1.0
    deg = W.sum(axis=1)
    vol = H.T @ deg
    assoc = np.einsum("ik,ik->k", H, W @ H)
    with np.errstate(all="ignore"):
        terms = np.where(vol > 0, (vol - assoc) / vol, 0.0)
    return float(terms.sum())


def _check(problem, solution):
    W = np.asarray(problem["similarity_matrix"], dtype=np.float64)
    k = int(problem["n_clusters"])
    if W.ndim != 2 or W.shape[0] != W.shape[1] or k < 1:
        return False
    N = W.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    labels = _as_int_array(solution["labels"], shape=(N,))
    if labels is None:
        return False
    if N == 0:
        return True
    n_distinct = int(np.unique(labels).size)
    if n_distinct > k or n_distinct < min(2, k, N):
        return False
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (numbers.Integral, np.integer)):
            return False
        if int(nc) not in (k, n_distinct):
            return False
    if k == 1 or k >= N:
        return True                      # every labelling with <= k distinct labels is as good as the reference

    ref = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                             random_state=42).fit_predict(W)
    ref = np.asarray(ref, dtype=np.int64)
    if adjusted_rand_score(ref, labels) >= _ARI_OK:
        return True

    Ws = 0.5 * (W + W.T)
    L, dd = laplacian(Ws, normed=True, return_diag=True)
    nev = min(k + 1, N)
    evals, evecs = scipy.linalg.eigh(L, subset_by_index=[0, nev - 1])
    gap = float(evals[k] - evals[k - 1]) if nev > k else math.inf
    if gap > _GAP:
        dd = np.where(dd > 0, dd, 1.0)
        E = evecs[:, :k] / dd[:, None]
        total = _kmeans_cost(E, np.zeros(N, dtype=np.int64))
        return _kmeans_cost(E, labels) <= _RATIO * _kmeans_cost(E, ref) + 1e-9 * total
    return _ncut(Ws, labels) <= _RATIO * _ncut(Ws, ref) + 1e-9
