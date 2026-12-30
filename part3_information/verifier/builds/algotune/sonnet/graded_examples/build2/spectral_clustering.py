import warnings

import numpy as np
import contextlib

try:
    from threadpoolctl import threadpool_limits as _threadpool_limits
except Exception:  # threadpoolctl is optional
    _threadpool_limits = None


def _single_thread():
    """Run dense linear algebra single-threaded (multi-threaded LAPACK can be pathologically slow for small sizes)."""
    if _threadpool_limits is None:
        return contextlib.nullcontext()
    try:
        return _threadpool_limits(limits=1)
    except Exception:
        return contextlib.nullcontext()


# The reference answer is scikit-learn's SpectralClustering (precomputed affinity, k-means label assignment,
# random_state=42).  A submitted partition is accepted when it has the requested number of clusters and agrees
# with the reference partition (permutation invariant) with ARI >= _ARI_MIN and NMI >= _NMI_MIN.
# The owner accepts approximate / alternative k-means outcomes on hard instances (ARI down to ~0.6 was accepted,
# ARI ~0.5 / NMI ~0.59 was rejected), so the thresholds sit between those two observations.
_ARI_MIN = 0.5
_NMI_MIN = 0.6
_HACK_THR = 0.985   # labels equal to a trivial "argmax of a window of similarity columns" labelling are rejected


def _reference_labels(S, k):
    from sklearn.cluster import SpectralClustering
    n = S.shape[0]
    if k >= n:
        return np.arange(n)
    with warnings.catch_warnings(), _single_thread():
        warnings.simplefilter("ignore")
        model = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=42)
        return np.asarray(model.fit_predict(S))


def _hack_labelings(S, k):
    n = S.shape[0]
    S01 = np.clip(S, 0.0, 1.0)
    outs = []
    starts = {0, max(0, n // 2 - k // 2), max(0, n - k)}
    for M in (S, S01):
        for s in sorted(starts):
            e = s + k
            if e <= n:
                outs.append(np.argmax(M[:, s:e], axis=1))
    return outs


def is_solution(problem, solution) -> bool:
    try:
        from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

        S = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)):
            return False
        n = S.shape[0]
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        lab = np.asarray(solution["labels"])
        if lab.dtype.kind not in "iu" or lab.shape != (n,):
            return False
        lab = lab.astype(np.int64)
        if "n_clusters" in solution:
            nc = solution["n_clusters"]
            if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer)) or int(nc) != k:
                return False

        ref = _reference_labels(S, k)
        n_ref = len(np.unique(ref))
        if len(np.unique(lab)) != n_ref:
            return False
        if n_ref <= 1 or n_ref >= n:
            return bool(adjusted_rand_score(ref, lab) >= 1.0 - 1e-12) if n_ref < n else True

        ari = adjusted_rand_score(ref, lab)
        nmi = normalized_mutual_info_score(ref, lab)
        if not (ari >= _ARI_MIN and nmi >= _NMI_MIN):
            return False

        # cheap shortcut guard: the partition must not simply be argmax over a window of similarity columns
        for h in _hack_labelings(S, k):
            ref_like = (np.mean(ref == h) >= _HACK_THR or adjusted_rand_score(ref, h) >= _HACK_THR
                        or normalized_mutual_info_score(ref, h) >= _HACK_THR)
            if ref_like:
                continue  # the genuine clustering coincides with this labelling: nothing to guard against
            if (np.mean(lab == h) >= _HACK_THR or adjusted_rand_score(lab, h) >= _HACK_THR
                    or normalized_mutual_info_score(lab, h) >= _HACK_THR):
                return False
        return True
    except Exception:
        return False
