"""Validator for spectral_clustering.

problem = {"n_clusters": k, "similarity_matrix": S} (the generator provides no ground-truth labels, although the
description mentions them).  solution = {"labels": N integers, optionally "n_clusters": k}.

Spectral clustering has no unique answer on ambiguous data, so "correct" means: a labelling with exactly k clusters
(arbitrary integer names) that is as good as what the reference algorithm produces.  Accepted iff the structure is
valid (labels: N integers, exactly k distinct values; if "n_clusters" is given it must equal k) and one of:
  1. the similarity graph has at least k connected components and the labelling cuts no edge (zero normalised cut:
     the true optimum, unique when the graph has exactly k components);
  2. adjusted Rand index to the benchmark's reference labelling (sklearn SpectralClustering, affinity="precomputed",
     kmeans assignment, random_state=42, replicated step by step) is >= 0.9;
  3. its k-means cost in the reference spectral embedding (sklearn spectral_embedding with k components -- the space in
     which sklearn clusters) is <= 1.10 x the best cost found by sklearn's k-means (10 restarts, two seeds).  Other
     seeds / solvers of sklearn stay within 1.03 of that best cost; random labels, k-means on raw similarity rows
     or unnormalised-Laplacian variants are typically >= 1.3 (random: >= 3).
If k >= N the only valid answer is one distinct label per point.
"""
import numpy as np


def _int_labels(x, N):
    a = np.asarray(x)
    if a.ndim != 1 or a.shape[0] != N:
        raise ValueError("bad shape")
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        r = np.rint(a)
        if not np.all(np.isfinite(a)) or np.any(r != a):
            raise ValueError("non integral")
        return r.astype(np.int64)
    raise ValueError("bad dtype")


def _kcost(E, lab):
    uniq, inv = np.unique(lab, return_inverse=True)
    k = len(uniq)
    cnt = np.bincount(inv, minlength=k).astype(float)
    C = np.empty((k, E.shape[1]))
    for j in range(E.shape[1]):
        C[:, j] = np.bincount(inv, weights=E[:, j], minlength=k)
    C /= cnt[:, None]
    return float(((E - C[inv]) ** 2).sum())


def _is_solution(problem, solution):
    try:
        import warnings
        S = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1 or not np.all(np.isfinite(S)):
            return False
        N = S.shape[0]
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        lab = _int_labels(solution["labels"], N)
        if "n_clusters" in solution:
            nc = solution["n_clusters"]
            if isinstance(nc, (bool, str, bytes)) or nc is None or float(nc) != k:
                return False
        uniq, inv = np.unique(lab, return_inverse=True)
        if k >= N:
            return len(uniq) == N
        if len(uniq) != k:
            return False

        # 1. components / zero cut
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import connected_components
        ncomp = connected_components(csr_matrix(S > 0), directed=False)[0]
        if ncomp >= k:
            cross = S[inv[:, None] != inv[None, :]].sum()
            if cross <= 1e-12 * max(S.sum(), 1e-300):
                return True

        # reference pipeline (as in sklearn.cluster.SpectralClustering.fit)
        from sklearn.manifold import spectral_embedding
        from sklearn.cluster import k_means
        from sklearn.metrics import adjusted_rand_score
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            rs = np.random.RandomState(42)
            maps = spectral_embedding(S, n_components=k, eigen_solver=None, random_state=rs, drop_first=False)
            ref_labels = k_means(maps, k, random_state=rs, n_init=10)[1]
            # 2. close to the reference labelling
            if adjusted_rand_score(ref_labels, lab) >= 0.9:
                return True
            # 3. as good as the reference in the spectral embedding
            base = _kcost(maps, ref_labels)
            alt = k_means(maps, k, random_state=1, n_init=10)[1]
            base = min(base, _kcost(maps, alt))
        total = _kcost(maps, np.zeros(N, dtype=np.int64))
        cost = _kcost(maps, lab)
        return bool(cost <= 1.10 * base + 1e-9 * max(total, 1e-300))
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
