import contextlib
import warnings
import numpy as np

try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None

# A labelling is accepted if its k-means cost is at most (1 + _REL_TOL) times the cost of the reference k-means
# (sklearn, k-means++, run to convergence).  Local optima of Lloyd's algorithm differ by ~+-0.5% between runs and the
# owner accepts a custom k-means++/Lloyd solver whose cost is up to ~1% above a reference run.
_REL_TOL = 0.03


def _single_thread():
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def _cost(X, labels, k):
    """Sum of squared distances of the points to the mean of their cluster."""
    counts = np.bincount(labels, minlength=k).astype(np.float64)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, labels, X)
    nz = counts > 0
    means = np.zeros_like(sums)
    means[nz] = sums[nz] / counts[nz][:, None]
    d = X - means[labels]
    return float(np.sum(d * d))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=np.float64)
        k = int(problem["k"])
        if X.ndim != 2 or X.shape[0] == 0 or k < 1 or not np.all(np.isfinite(X)):
            return False
        n = X.shape[0]
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        L = np.asarray(solution)
        if L.ndim != 1 or L.shape[0] != n or L.dtype.kind not in "iu":
            return False
        L = L.astype(np.int64)
        if L.min() < 0 or L.max() >= k:
            return False
        # exactly k non-empty clusters (as many as there are points when k > n)
        if np.unique(L).size != min(k, n):
            return False
        cost = _cost(X, L, k)

        from sklearn.cluster import KMeans
        with _single_thread(), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            km = KMeans(n_clusters=k, n_init=1, random_state=0).fit(X)
        ref_cost = float(km.inertia_)
        # (the reference's own labelling cost can only be lower than or equal to its inertia)
        ref_cost = min(ref_cost, _cost(X, km.labels_.astype(np.int64), k))
        return bool(cost <= ref_cost * (1.0 + _REL_TOL) + 1e-9)
    except Exception:
        return False
