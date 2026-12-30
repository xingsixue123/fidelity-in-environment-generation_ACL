import warnings
import numpy as np

_COST_TOL = 0.015  # allowed relative excess of the k-means cost over the (deterministic) sklearn reference run


def _labels_array(v, n, k):
    """Return int64 label array of length n with values in [0,k), or None."""
    if v is None or isinstance(v, (str, bytes, dict, set)):
        return None
    if isinstance(v, np.ndarray):
        arr = v
    elif isinstance(v, (list, tuple)):
        if len(v) != n:
            return None
        for e in v:
            # only genuine integers: no bool / float / None / str / nested
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (int, np.integer)):
                return None
        arr = np.asarray(v)
    else:
        return None
    if arr.ndim != 1 or arr.shape[0] != n or arr.dtype.kind not in 'iu':
        return None
    arr = arr.astype(np.int64)
    if n and (arr.min() < 0 or arr.max() >= k):
        return None
    return arr


def _partition_cost(X, labels, k):
    cnt = np.bincount(labels, minlength=k).astype(np.float64)
    S = np.zeros((k, X.shape[1]))
    np.add.at(S, labels, X)
    mu = S / np.maximum(cnt, 1.0)[:, None]
    diff = X - mu[labels]
    return float(np.einsum('ij,ij->', diff, diff))


def is_solution(problem, solution):
    try:
        X = np.asarray(problem['X'], dtype=np.float64)
        k = int(problem['k'])
        if X.ndim != 2 or X.shape[0] == 0 or k < 1 or not np.all(np.isfinite(X)):
            return False
        n = X.shape[0]
        labels = _labels_array(solution, n, k)
        if labels is None:
            return False
        cost = _partition_cost(X, labels, k)
        total = float(((X - X.mean(axis=0)) ** 2).sum())
        slack = 1e-9 * max(total, 1e-300)
        if k == 1:
            return True
        if k >= n:
            # reference optimum is 0 (every point its own cluster)
            return bool(cost <= slack)
        from sklearn.cluster import KMeans
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            km = KMeans(n_clusters=k, n_init=1, random_state=0).fit(X)
        ref_labels = np.asarray(km.labels_, dtype=np.int64)
        ref_cost = _partition_cost(X, ref_labels, k)
        return bool(cost <= ref_cost * (1.0 + _COST_TOL) + slack)
    except Exception:
        return False
