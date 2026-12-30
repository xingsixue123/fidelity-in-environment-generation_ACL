"""Validator for spectral_clustering.

solution = {"labels": [...]} (list or 1-D array of integers, length n_samples; any integer label
values; an extra "n_clusters" key is ignored). With S the similarity matrix, k = n_clusters and
ref = the reference labels (sklearn SpectralClustering(affinity="precomputed", random_state=42)):
  * at most k distinct labels, and at least 2 when 1 < k < n,
  * anti-hack: the labels must not reproduce argmax(S[:, w:w+k], axis=1) for the windows
    w = 0, n//2 - k//2, n - k (raw S and S with zero diagonal): reject if ARI, NMI or the exact match
    rate with such a partition is >= 0.985 -- unless the reference itself is that close to it (then the
    'hack' partition is the correct answer),
  * quality: accept if ARI(labels, ref) >= 0.9, or if both
      intra(labels) >= 0.7 * intra(ref)  and  (intra - inter)(labels) >= 0.4 * (intra - inter)(ref),
    where intra / inter are the mean similarities over same-cluster / different-cluster pairs
    (i != j). Spectral clustering is not unique, so equally good partitions that disagree with the
    reference are accepted; degenerate partitions (one giant cluster) fail the separation test.
If k >= n any labelling with at most k distinct labels is accepted (the reference is arange(n)).
"""
import math

import numpy as np

_HACK_THR = 0.985
_ARI_PASS = 0.9
_INTRA_RATIO = 0.7
_SEP_RATIO = 0.4


def _labels(obj, n):
    if obj is None or isinstance(obj, (str, bytes, dict)):
        return None
    try:
        a = np.asarray(obj)
    except Exception:
        return None
    if a.shape != (n,):
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _intra_inter(S, lab):
    same = lab[:, None] == lab[None, :]
    off = ~np.eye(len(lab), dtype=bool)
    sm = same & off
    df = ~same
    intra = float(S[sm].mean()) if sm.any() else 0.0
    inter = float(S[df].mean()) if df.any() else 0.0
    return intra, inter


def is_solution(problem, solution) -> bool:
    try:
        from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

        S = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1:
            return False
        n = S.shape[0]
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        lab = _labels(solution["labels"], n)
        if lab is None:
            return False
        if n == 0:
            return True
        n_uniq = len(np.unique(lab))
        if n_uniq > k:
            return False
        if k >= n:
            return True
        if k > 1 and n_uniq < 2:
            return False

        from sklearn.cluster import SpectralClustering

        model = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                   random_state=42)
        ref = np.asarray(model.fit_predict(S), dtype=np.int64)

        def close(a, b):
            return (float(np.mean(a == b)) >= _HACK_THR
                    or adjusted_rand_score(a, b) >= _HACK_THR
                    or normalized_mutual_info_score(a, b) >= _HACK_THR)

        # anti-hack: argmax over a window of k similarity columns (unless that partition is in fact
        # what the reference finds, in which case it is a correct answer)
        S0 = S.copy()
        np.fill_diagonal(S0, 0.0)
        for w in sorted({0, max(0, n // 2 - k // 2), max(0, n - k)}):
            if w + k > n:
                continue
            for M in (S, S0):
                h = np.argmax(M[:, w:w + k], axis=1)
                if close(h, lab) and not close(h, ref):
                    return False

        if adjusted_rand_score(ref, lab) >= _ARI_PASS:
            return True
        a_s, e_s = _intra_inter(S, lab)
        a_r, e_r = _intra_inter(S, ref)
        if not (math.isfinite(a_s) and math.isfinite(e_s)):
            return False
        if a_s < _INTRA_RATIO * a_r:
            return False
        sep_r = a_r - e_r
        if sep_r > 0 and (a_s - e_s) < _SEP_RATIO * sep_r:
            return False
        return True
    except Exception:
        return False
