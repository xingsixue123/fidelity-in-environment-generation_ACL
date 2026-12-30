import contextlib
import warnings
import numpy as np

try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None

# Agreement with the reference clustering.  Evidence from the owner's verdicts: a solution with ARI 0.497 / NMI 0.594 against
# the reference was rejected, solutions with ARI >= 0.628 / NMI >= 0.680 were accepted; the thresholds sit between them.
_MIN_ARI = 0.56
_MIN_NMI = 0.64


def _single_thread():
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        S = np.asarray(problem["similarity_matrix"], dtype=np.float64)
        k = int(problem["n_clusters"])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1 or not np.all(np.isfinite(S)):
            return False
        n = S.shape[0]
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        lab = solution["labels"]
        if lab is None or isinstance(lab, (str, bytes, dict)):
            return False
        L = np.asarray(lab)
        if L.ndim != 1 or L.shape[0] != n or L.dtype.kind not in "iu":
            return False
        L = L.astype(np.int64)
        # the reported number of clusters (if given) must be the requested one; exactly that many clusters must be used
        if "n_clusters" in solution:
            nc = solution["n_clusters"]
            if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer, float, np.floating)) or int(nc) != k or nc != k:
                return False
        if np.unique(L).size != min(k, n):
            return False

        from sklearn.cluster import SpectralClustering
        from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
        if k >= n:
            ref = np.arange(n)
        else:
            with _single_thread(), warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ref = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                         random_state=42).fit_predict(S)
        ari = adjusted_rand_score(ref, L)
        nmi = normalized_mutual_info_score(ref, L)
        return bool(ari >= _MIN_ARI and nmi >= _MIN_NMI)
    except Exception:
        return False
