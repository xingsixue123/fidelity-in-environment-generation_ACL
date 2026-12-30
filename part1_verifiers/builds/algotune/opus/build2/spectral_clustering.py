"""Validator for the spectral_clustering task.

Solution: {"labels": N integer labels, optional "n_clusters": int}.  Spectral clustering has no unique
answer (k-means on the spectral embedding has many local optima and the reference itself is one random
run), so the solution is judged on the embedding it is supposed to cluster:
  * labels: N integers (any integer values); exactly min(k, N) distinct labels (if n_clusters >= N the
    reference returns one cluster per point, which is the only accepted answer then); an optional
    "n_clusters" entry must equal the number of distinct labels;
  * the spectral embedding is computed exactly like sklearn (scipy normalized Laplacian, top-k eigenvectors,
    dense eigh) in three standard normalisations: sklearn's (eigenvectors / sqrt(degree)), raw eigenvectors,
    and row-normalised eigenvectors (Ng-Jordan-Weiss);
  * in each embedding the validator runs k-means (sklearn, k-means++, n_init=1, seeds 0..4) to obtain the
    best cost c_best and the spread c_worst/c_best of k-means' own local optima on this instance;
  * the solution is accepted if, in at least one embedding, its k-means cost (within-cluster sum of squares
    of the embedded points under the given labels) is <= c_best * (1 + margin), margin = clip(4*(spread-1),
    0.05, 0.6) -- i.e. it is as good as what k-means itself produces on the spectral embedding;
  * as a safety net a labelling with ARI >= 0.95 against the validator's best k-means labelling is accepted.
Random labels, merged clusters, single clusters and clusterings that ignore the graph structure fail.
"""
import numbers

import numpy as np

N_SEEDS = 5
MIN_MARGIN = 0.05
MAX_MARGIN = 0.6
SPREAD_FACTOR = 4.0
ARI_ACCEPT = 0.95


def _labels(x, n):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    if a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    if a.dtype.kind == "O":
        out = np.empty(n, dtype=np.int64)
        for i, e in enumerate(a):
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                out[i] = int(e)
            elif isinstance(e, (float, np.floating)) and float(e).is_integer():
                out[i] = int(e)
            else:
                return None
        return out
    return None


def _kcost(E, lab):
    """Within-cluster sum of squares of the rows of E under labels lab (lab in 0..m-1)."""
    m = int(lab.max()) + 1
    counts = np.bincount(lab, minlength=m).astype(np.float64)
    sums = np.zeros((m, E.shape[1]))
    np.add.at(sums, lab, E)
    sq = float(np.einsum("ij,ij->", E, E))
    nz = counts > 0
    return sq - float(np.sum(np.einsum("ij,ij->i", sums[nz], sums[nz]) / counts[nz]))


def _embeddings(W, k):
    import scipy.linalg
    from scipy.sparse.csgraph import laplacian
    N = W.shape[0]
    L, dd = laplacian(W, normed=True, return_diag=True)
    L = np.asarray(L, dtype=np.float64)
    Mneg = -0.5 * (L + L.T)
    kk = min(k + 1, N)
    w, U = scipy.linalg.eigh(Mneg, subset_by_index=[N - kk, N - 1])
    w = w[::-1]
    U = U[:, ::-1]
    gap = float(w[k - 1] - w[k]) if kk > k else np.inf
    U = U[:, :k]
    dd = np.asarray(dd, dtype=np.float64)
    dd = np.where(dd > 0, dd, 1.0)
    E1 = U / dd[:, None]
    E2 = U
    nr = np.linalg.norm(U, axis=1, keepdims=True)
    E3 = U / np.where(nr > 0, nr, 1.0)
    return [E1, E2, E3], gap


def _ncut(W0, deg, lab):
    m = int(lab.max()) + 1
    tot = 0.0
    for c in range(m):
        idx = np.nonzero(lab == c)[0]
        if idx.size == 0:
            continue
        vol = float(deg[idx].sum())
        if vol <= 0:
            continue
        assoc = float(W0[np.ix_(idx, idx)].sum())
        tot += (vol - assoc) / vol
    return tot


def _check(problem, solution):
    W = np.asarray(problem["similarity_matrix"], dtype=np.float64)
    k = problem["n_clusters"]
    if isinstance(k, bool) or int(k) != k:
        return False
    k = int(k)
    if W.ndim != 2 or W.shape[0] != W.shape[1] or k < 1 or not np.all(np.isfinite(W)):
        return False
    N = W.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    lab = _labels(solution["labels"], N)
    if lab is None:
        return False
    if N == 0:
        return True
    uniq, lab = np.unique(lab, return_inverse=True)
    lab = lab.astype(np.int64).ravel()
    n_used = uniq.size
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (numbers.Real, np.integer, np.floating)):
            return False
        if float(nc) != float(n_used):
            return False
    if k >= N:
        return n_used == N
    if n_used != k:
        return False
    if k == 1:
        return True

    W = 0.5 * (W + W.T)
    Es, gap = _embeddings(W, k)

    import warnings
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score
    best_labels = None
    accepted = False
    for j, E in enumerate(Es):
        costs = []
        labs = []
        for s in range(N_SEEDS):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                lj = KMeans(n_clusters=k, n_init=1, random_state=s).fit(E).labels_
            lj = np.asarray(lj, dtype=np.int64)
            costs.append(_kcost(E, lj))
            labs.append(lj)
        costs = np.asarray(costs)
        i_best = int(np.argmin(costs))
        c_best, c_worst = float(costs[i_best]), float(costs.max())
        if j == 0:
            best_labels = labs[i_best]
        spread = c_worst / c_best if c_best > 0 else 1.0
        margin = min(MAX_MARGIN, max(MIN_MARGIN, SPREAD_FACTOR * (spread - 1.0)))
        c_sol = _kcost(E, lab)
        scale = float(np.einsum("ij,ij->", E, E))
        if c_sol <= c_best * (1.0 + margin) + 1e-12 * scale:
            accepted = True
            break
    if accepted:
        return True
    if adjusted_rand_score(best_labels, lab) >= ARI_ACCEPT:
        return True
    if not (gap > 1e-9):
        # top-k eigenspace not unique: the embedding is ill-defined; judge by normalized cut instead
        W0 = W.copy()
        np.fill_diagonal(W0, 0.0)
        deg = W0.sum(axis=1)
        return bool(_ncut(W0, deg, lab) <= 1.05 * _ncut(W0, deg, best_labels) + 1e-12)
    return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
