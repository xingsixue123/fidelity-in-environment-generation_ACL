"""Validator for the spectral_clustering task.

The answer is a dict with "labels" (one integer per sample; any label values, the clustering is compared up to
renaming) and optionally "n_clusters" (if present it must equal the problem's n_clusters).  Requirements:
  * exactly n_clusters distinct labels (non-empty clusters) - "proper handling of the specified number of clusters";
  * clustering quality comparable to the reference (scikit-learn SpectralClustering, affinity='precomputed',
    random_state=42, as in the task module).  Spectral clustering is a heuristic for the normalised cut
        NCut(C) = sum_c cut(C_c, V \\ C_c) / vol(C_c)
    of the similarity graph, and different legitimate implementations (other seeds, eigen-solvers, label
    assignment strategies) can disagree a lot on hard instances (ARI down to ~0.4) while reaching similar NCut.
    So the answer is accepted if ARI(labels, reference) >= 0.8, or
        NCut(labels) <= NCut(ref) + 0.25 * max(0, NCut(rand) - NCut(ref)),
    where rand is a fixed pseudo-random labelling into n_clusters groups (the "no information" baseline).
    Measured on generated instances, legitimate variants stay below ~0.11 on that scale; random / degenerate
    labellings are at ~1.
"""
import math

import numpy as np

ARI_OK = 0.8
NCUT_FRACTION = 0.25


def _labels(sol, n):
    if sol is None or isinstance(sol, (str, bytes, dict, set)):
        return None
    if isinstance(sol, np.ndarray):
        if sol.ndim != 1:
            return None
        if sol.dtype.kind in "iu":
            return sol.astype(np.int64)
        if sol.dtype.kind == "f":
            if not np.all(np.isfinite(sol)) or not np.all(sol == np.round(sol)):
                return None
            return sol.astype(np.int64)
        if sol.dtype != object:
            return None
        sol = sol.tolist()
    if not isinstance(sol, (list, tuple)):
        return None
    vals = list(sol)
    out = np.empty(len(vals), dtype=np.int64)
    for i, v in enumerate(vals):
        if isinstance(v, (bool, np.bool_)):
            return None
        if isinstance(v, (int, np.integer)):
            out[i] = int(v)
        elif isinstance(v, (float, np.floating)) and math.isfinite(float(v)) and float(v) == int(v):
            out[i] = int(v)
        else:
            return None
    return out


def _ncut(S, deg, labels):
    _, inv = np.unique(labels, return_inverse=True)
    k = int(inv.max()) + 1
    from scipy.sparse import csr_matrix
    H = csr_matrix((np.ones(len(inv)), (np.arange(len(inv)), inv)), shape=(len(inv), k))
    SH = np.asarray(H.T @ S)                       # k x N : row c = sum of rows of S in cluster c
    assoc = np.bincount(inv, weights=SH[inv, np.arange(len(inv))], minlength=k)  # sum_{i,j in c} S_ij
    vol = np.bincount(inv, weights=deg, minlength=k)
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = np.where(vol > 0, (vol - assoc) / np.where(vol > 0, vol, 1.0), 0.0)
    return float(np.sum(terms))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    S = np.asarray(problem["similarity_matrix"], dtype=np.float64)
    k = problem["n_clusters"]
    if isinstance(k, bool) or S.ndim != 2 or S.shape[0] != S.shape[1]:
        return False
    k = int(k)
    N = S.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer, float, np.floating)):
            return False
        if float(nc) != k:
            return False
    lab = _labels(solution["labels"], N)
    if lab is None or lab.shape != (N,):
        return False
    if N == 0:
        return True
    if k >= N:
        return len(np.unique(lab)) == N  # every point its own cluster (the task's trivial solution)
    if len(np.unique(lab)) != k:
        return False

    import warnings
    from sklearn.cluster import SpectralClustering
    from sklearn.metrics import adjusted_rand_score
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                 random_state=42).fit_predict(S)
    ref = np.asarray(ref, dtype=np.int64)
    if adjusted_rand_score(ref, lab) >= ARI_OK:
        return True

    deg = S.sum(axis=1)
    nc_sol = _ncut(S, deg, lab)
    nc_ref = _ncut(S, deg, ref)
    rnd = np.random.default_rng(12345).integers(0, k, N)
    rnd[:k] = np.arange(k)
    nc_rand = _ncut(S, deg, rnd)
    allowed = nc_ref + NCUT_FRACTION * max(0.0, nc_rand - nc_ref) + 1e-9 * (1.0 + abs(nc_ref))
    return nc_sol <= allowed
