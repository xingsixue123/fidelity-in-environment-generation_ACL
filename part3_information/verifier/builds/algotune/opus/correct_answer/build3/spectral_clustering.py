"""Validator for the spectral_clustering task.

The generated problems carry no ground-truth labels, and spectral clustering of weakly
structured data has no unique answer, so the labelling is judged by clustering quality
relative to the reference pipeline (sklearn SpectralClustering, affinity='precomputed',
assign_labels='kmeans', random_state=42), which is reproduced exactly here
(spectral_embedding + k_means sharing one RandomState(42)).

Format: {"labels": N integer labels} (list or array; label values are arbitrary names),
at most n_clusters distinct labels (more clusters would trivially lower any cost);
an optional "n_clusters" entry must be an integer equal to the requested n_clusters or
to the number of distinct labels used.  (If n_clusters >= N the reference puts every
point in its own cluster; the rules below then require the same.)

Quality: accepted if EITHER
  (1) its k-means cost in the reference's spectral embedding (the normalised-Laplacian
      embedding sklearn clusters) is <= 1.5 x the reference labelling's cost (+1e-9 of
      the embedding's total variance).  Legitimate variants (other seeds, 'discretize',
      Ng-Jordan-Weiss row-normalised embedding) measured <= 1.3x; random labels >= 2.7x,
      30%-corrupted reference labels >= 1.9x, a single cluster far more; OR
  (2) it uses as many clusters as the reference and its normalised cut
      sum_c cut(C, V\\C) / vol(C) is <= the reference's (relative 1e-9 slack): at least
      as good for the objective spectral clustering relaxes, independent of the
      (possibly non-unique) eigenbasis, e.g. on graphs with more components than k.
"""
import numpy as np


def _labels(x, N):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.ndim != 1 or a0.shape[0] != N:
        return None
    if N == 0:
        return np.zeros(0, dtype=np.int64)
    if a0.dtype.kind in "iu":
        return a0.astype(np.int64)
    if a0.dtype.kind == "f":
        if not np.all(np.isfinite(a0)) or not np.all(a0 == np.round(a0)):
            return None
        return a0.astype(np.int64)
    if a0.dtype.kind == "O":
        vals = []
        for v in a0.tolist():
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return None
            vals.append(int(v))
        return np.array(vals, dtype=np.int64)
    return None


def _emb_cost(E, lab):
    _, inv = np.unique(lab, return_inverse=True)
    m = int(inv.max()) + 1
    counts = np.bincount(inv, minlength=m).astype(np.float64)
    sums = np.zeros((m, E.shape[1]))
    np.add.at(sums, inv, E)
    mu = sums / counts[:, None]
    diff = E - mu[inv]
    return float(np.sum(diff * diff))


def _ncut(S, lab):
    _, inv = np.unique(lab, return_inverse=True)
    m = int(inv.max()) + 1
    Z = np.zeros((S.shape[0], m))
    Z[np.arange(S.shape[0]), inv] = 1.0
    SZ = S @ Z
    vol = SZ.sum(axis=0)
    within = np.einsum("ic,ic->c", Z, SZ)
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = np.where(vol > 0, (vol - within) / vol, 0.0)
    return float(np.sum(terms))


def _check(problem, solution):
    S = np.asarray(problem["similarity_matrix"], dtype=np.float64)
    k = problem["n_clusters"]
    if isinstance(k, (bool, np.bool_)):
        return False
    k = int(k)
    if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1:
        return False
    N = S.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    lab = _labels(solution["labels"], N)
    if lab is None:
        return False
    if N == 0:
        return True
    nlab = int(np.unique(lab).size)
    if nlab > k:
        return False
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer)):
            if not (isinstance(nc, (float, np.floating)) and float(nc).is_integer()):
                return False
        if int(nc) not in (k, nlab):
            return False

    if k >= N:
        # the reference assigns every point its own cluster
        return nlab == N

    from sklearn.cluster import k_means
    from sklearn.manifold import spectral_embedding

    rs = np.random.RandomState(42)
    E = spectral_embedding(S, n_components=k, random_state=rs, eigen_tol="auto",
                           drop_first=False)
    ref = k_means(E, k, random_state=rs, n_init=10)[1]
    total = float(np.sum((E - E.mean(axis=0)) ** 2))
    c_ref = _emb_cost(E, ref)
    c_sol = _emb_cost(E, lab)
    if c_sol <= 1.5 * c_ref + 1e-9 * total:
        return True
    n_ref = int(np.unique(ref).size)
    if nlab == n_ref:
        nc_ref = _ncut(S, ref)
        nc_sol = _ncut(S, lab)
        if nc_sol <= nc_ref * (1.0 + 1e-9) + 1e-12:
            return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
