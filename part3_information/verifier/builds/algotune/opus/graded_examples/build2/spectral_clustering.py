"""Validator for spectral_clustering.

Solution {"labels": n integer labels, optional "n_clusters"}.  Checks: one integer label per sample; exactly
min(n_clusters, n_samples) distinct labels (fewer clusters would make the cut trivially small); if "n_clusters" is
reported it must equal that number of used clusters; and clustering quality: the normalized cut
    Ncut = sum_c cut(C, not C) / vol(C)       (similarity graph without self-loops)
which normalized spectral clustering minimises, must be no worse than that of the benchmark reference
(sklearn SpectralClustering(affinity="precomputed", random_state=42), deterministic) by more than 5% (+1e-3 * k),
and the normalized association k - Ncut must be at least 95% of the reference's (-1e-3 * k); the second condition
matters for weakly structured graphs whose Ncut is close to its maximum k.
Labels are compared only through the partition they induce (any label names / permutation accepted).
"""
import numbers

import numpy as np

_REL_SLACK = 0.05
_ABS_SLACK = 1e-3


def _labels(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype == object or a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _ncut(W, labels):
    _, inv = np.unique(labels, return_inverse=True)
    k = int(inv.max()) + 1 if inv.size else 0
    H = np.zeros((W.shape[0], k))
    H[np.arange(W.shape[0]), inv] = 1.0
    deg = W.sum(axis=1)
    vol = H.T @ deg
    within = np.einsum("ic,ij,jc->c", H, W, H)
    cut = vol - within
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = np.where(vol > 0, cut / np.where(vol > 0, vol, 1.0), 0.0)
    return float(np.sum(terms))


def _reference_labels(S, k):
    """Benchmark reference (random_state=42); other seeds only if it does not produce k clusters."""
    n = S.shape[0]
    if k >= n:
        return np.arange(n)
    import warnings
    from sklearn.cluster import SpectralClustering
    for rs in (42, 0, 1):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=rs)
            try:
                lab = np.asarray(model.fit_predict(S))
            except Exception:
                continue
        if np.unique(lab).size == k:
            return lab
    return None


def _check(problem, solution):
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
    used = int(np.unique(lab).size)
    if used != min(k, n):
        return False
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, numbers.Integral) or int(nc) != used:
            return False
    if k >= n:
        return True
    W = S.copy()
    np.fill_diagonal(W, 0.0)
    ref = _reference_labels(S, k)
    nc_sol = _ncut(W, lab)
    if ref is None or np.unique(ref).size != k:
        return True
    nc_ref = _ncut(W, ref)
    if nc_sol > nc_ref * (1.0 + _REL_SLACK) + _ABS_SLACK * k:
        return False
    # normalized association k - Ncut (sum_c within(C)/vol(C)) must also be within 5%: this matters when Ncut is
    # close to its maximum k (weak structure), where a 5% Ncut slack alone would admit near-random partitions
    as_sol, as_ref = k - nc_sol, k - nc_ref
    return as_sol >= as_ref * (1.0 - _REL_SLACK) - _ABS_SLACK * k


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
