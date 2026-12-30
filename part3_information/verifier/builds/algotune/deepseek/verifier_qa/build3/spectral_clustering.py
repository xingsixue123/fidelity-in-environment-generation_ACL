import numpy as np
import scipy.sparse
import scipy.sparse.csgraph
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _canon(labels):
    mapping = {}
    out = []
    for value in labels:
        key = int(value)
        if key not in mapping:
            mapping[key] = len(mapping)
        out.append(mapping[key])
    return tuple(out)


def _parse_labels(raw, n):
    if not isinstance(raw, (list, tuple, np.ndarray)):
        return None
    if len(raw) != n:
        return None
    labels = []
    for value in raw:
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, np.integer)):
            lab = int(value)
        elif isinstance(value, (float, np.floating)):
            f = float(value)
            if not np.isfinite(f) or not f.is_integer():
                return None
            lab = int(f)
        else:
            return None
        if lab < 0:
            return None
        labels.append(lab)
    return np.asarray(labels, dtype=int)


def _ncut(S, labels):
    total = 0.0
    for c in np.unique(labels):
        mask = labels == c
        vol = float(np.sum(S[mask, :]))
        if vol <= 1e-12:
            continue
        cut = float(np.sum(S[np.ix_(mask, ~mask)]))
        total += cut / vol
    return total


def _modularity(S, labels, degrees, two_m):
    if two_m <= 1e-12:
        return -np.inf
    expected = np.outer(degrees, degrees) / two_m
    same = labels[:, None] == labels[None, :]
    return float(np.sum((S - expected) * same) / two_m)


def _silhouette(S, labels):
    n = S.shape[0]
    if len(np.unique(labels)) < 2 or n <= 1:
        return None
    dist = np.sqrt(np.clip(1.0 - S, 0.0, None))
    np.fill_diagonal(dist, 0.0)
    try:
        return float(silhouette_score(dist, labels, metric='precomputed'))
    except Exception:
        return None


def _structural(S, labels, degrees, two_m):
    n = S.shape[0]
    iu = np.triu_indices(n, 1)
    vals = S[iu]
    same = labels[iu[0]] == labels[iu[1]]

    within = float(np.mean(vals[same])) if np.any(same) else 0.0
    between = float(np.mean(vals[~same])) if np.any(~same) else 0.0
    margin = within - between

    pair_rate = 0.0
    if vals.size:
        count = max(1, int(np.ceil(0.1 * vals.size)))
        order = np.argsort(vals)[-count:]
        pair_rate = float(np.mean(labels[iu[0][order]] == labels[iu[1][order]]))

    sil = _silhouette(S, labels)
    mod = _modularity(S, labels, degrees, two_m)
    return margin, pair_rate, sil, mod


def _reference_labels(S, k):
    n = S.shape[0]
    if k <= 0 or n == 0:
        return None, None
    if k >= n:
        return np.arange(n), np.zeros(n)
    degrees = np.sum(S, axis=1)
    inv = np.zeros(n, dtype=float)
    positive = degrees > 0
    inv[positive] = 1.0 / np.sqrt(degrees[positive])
    L = np.eye(n) - (inv[:, None] * S * inv[None, :])
    L = 0.5 * (L + L.T)
    try:
        eigvals, eigvecs = np.linalg.eigh(L)
    except Exception:
        return None, None
    U = eigvecs[:, :k].astype(float)
    norms = np.sqrt(np.sum(U * U, axis=1))
    positive = norms > 0
    U[positive] /= norms[positive, None]

    # Farthest-first initialisation.
    centers = [U[0].copy()]
    d2 = np.sum((U - U[0]) ** 2, axis=1)
    for _ in range(1, k):
        idx = int(np.argmax(d2))
        centers.append(U[idx].copy())
        d2 = np.minimum(d2, np.sum((U - U[idx]) ** 2, axis=1))
    centers = np.asarray(centers)

    labels = None
    for _ in range(15):
        d2 = np.sum((U[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        new_labels = np.argmin(d2, axis=1)
        new_centers = centers.copy()
        for c in range(k):
            mask = new_labels == c
            if np.any(mask):
                new_centers[c] = np.mean(U[mask], axis=0)
        if labels is not None and np.array_equal(new_labels, labels):
            labels = new_labels
            centers = new_centers
            break
        labels = new_labels
        centers = new_centers
    return labels, eigvals


def _is_weak(S, eigvals, k):
    n = S.shape[0]
    iu = np.triu_indices(n, 1)
    vals = S[iu]
    std = float(np.std(vals)) if vals.size else 0.0

    disconnected = False
    if n > 1:
        try:
            graph = scipy.sparse.csr_matrix((S > 0).astype(np.int8))
            ncomp, _ = scipy.sparse.csgraph.connected_components(graph, directed=False)
            disconnected = ncomp > 1
        except Exception:
            disconnected = False

    eigengap = np.inf
    if eigvals is not None and k < n and k >= 1:
        eigengap = float(eigvals[k] - eigvals[k - 1])
    return bool(std < 1e-3 or eigengap < 0.01 or disconnected)


def _matches_argmax_shortcut(S, k, target):
    # argmax over every contiguous k-column window of the similarity matrix
    n = S.shape[0]
    if k <= 0 or k > n:
        return False
    for start in range(0, n - k + 1):
        try:
            cand = _canon(np.argmax(S[:, start:start + k], axis=1))
        except Exception:
            continue
        if cand == target:
            return True
    return False


def _other_shortcuts(S, degrees, k):
    n = S.shape[0]
    patterns = []
    if k <= 0:
        return patterns
    # Contiguous index blocks.
    patterns.append(np.array([min(k - 1, int(i * k / n)) for i in range(n)], dtype=int))
    # Cyclic modulo pattern.
    patterns.append(np.array([i % k for i in range(n)], dtype=int))
    # Degree-ranked chunks.
    order = np.argsort(-degrees, kind='stable')
    deg_labels = np.empty(n, dtype=int)
    for rank, idx in enumerate(order):
        deg_labels[idx] = min(k - 1, int(rank * k / n))
    patterns.append(deg_labels)
    # Nearest neighbour by raw similarity.
    try:
        patterns.append(np.argmax(S, axis=1).astype(int))
    except Exception:
        pass
    return patterns


def _acceptance(ari, nmi, ncut_sol, ref_ncut, sil_sol, ref_sil, signals,
                thresholds):
    ari_thr, nmi_thr, ncut_slack, floor_ncut, floor_sil = thresholds
    quality = (ari >= ari_thr) or (nmi >= nmi_thr) or (ncut_sol <= ref_ncut + ncut_slack)
    floor = True
    if ncut_sol > ref_ncut + floor_ncut:
        floor = False
    if sil_sol is not None and ref_sil is not None:
        if sil_sol < ref_sil - floor_sil:
            floor = False
    return quality and floor


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        S = np.asarray(problem['similarity_matrix'], dtype=float)
        k = int(problem['n_clusters'])
        if S.ndim != 2 or S.shape[0] != S.shape[1]:
            return False
        n = S.shape[0]
        if not np.all(np.isfinite(S)):
            return False
        if not isinstance(solution, dict) or 'labels' not in solution:
            return False

        labels = _parse_labels(solution['labels'], n)
        if labels is None:
            return False
        if k < 1:
            return False
        if len(np.unique(labels)) != min(n, k):
            return False
        if n == 0:
            return True

        S = np.clip(S, 0.0, 1.0)
        np.fill_diagonal(S, 0.0)

        degrees = np.sum(S, axis=1)
        two_m = float(np.sum(degrees))
        target = _canon(labels)

        ref_labels, eigvals = _reference_labels(S, k)
        weak = _is_weak(S, eigvals, k)

        if weak:
            ari_thr, nmi_thr = 0.50, 0.50
            q_slack, margin, pair_thr = 0.20, 0.02, 0.50
            sil_thr, mod_thr = -0.02, -0.02
            floor_ncut, floor_sil = 0.35, 0.20
        else:
            ari_thr, nmi_thr = 0.65, 0.65
            q_slack, margin, pair_thr = 0.10, 0.05, 0.60
            sil_thr, mod_thr = 0.06, 0.04
            floor_ncut, floor_sil = 0.18, 0.10

        margin_s, pair_rate, sil_sol, mod = _structural(S, labels, degrees, two_m)
        signals = [margin_s >= margin, pair_rate >= pair_thr]
        sil_ok = sil_sol is not None and sil_sol >= sil_thr
        mod_ok = np.isfinite(mod) and mod >= mod_thr
        signals.extend([sil_ok, mod_ok])
        n_signals = int(sum(bool(x) for x in signals))

        if ref_labels is None:
            # No reference: only a non-weak graph with at least three
            # structural signals may pass.
            return (not weak) and n_signals >= 3

        U = None
        try:
            degrees_norm = np.sum(S, axis=1)
            inv = np.zeros(n)
            positive = degrees_norm > 0
            inv[positive] = 1.0 / np.sqrt(degrees_norm[positive])
            L = np.eye(n) - (inv[:, None] * S * inv[None, :])
            L = 0.5 * (L + L.T)
            _, eigvecs = np.linalg.eigh(L)
            if k <= n:
                U = eigvecs[:, :k]
                norms = np.sqrt(np.sum(U * U, axis=1))
                positive = norms > 0
                U[positive] /= norms[positive, None]
            else:
                U = None
        except Exception:
            U = None

        # Hard rejection of argmax-window shortcuts on the similarity matrix.
        if _matches_argmax_shortcut(S, k, target):
            return False

        ref_ncut = _ncut(S, ref_labels)
        ref_sil = _silhouette(S, ref_labels)
        ari = float(adjusted_rand_score(ref_labels, labels))
        nmi = float(normalized_mutual_info_score(ref_labels, labels))
        ncut_sol = _ncut(S, labels)

        thresholds = (ari_thr, nmi_thr, q_slack, floor_ncut, floor_sil)
        if not _acceptance(ari, nmi, ncut_sol, ref_ncut, sil_sol, ref_sil, signals, thresholds):
            return False
        if n_signals < 1:
            return False

        # Other shortcut-like answers need full reference agreement, the
        # floors and at least two structural signals.
        shortcut_like = False
        for pattern in _other_shortcuts(S, degrees, k):
            if len(pattern) != n:
                continue
            if _canon(pattern) == target:
                shortcut_like = True
                break
            try:
                if adjusted_rand_score(pattern, labels) >= 0.90:
                    shortcut_like = True
                    break
            except Exception:
                continue

        if shortcut_like:
            if not (ari >= ari_thr and nmi >= nmi_thr):
                return False
            if n_signals < 2:
                return False
            if not _acceptance(ari, nmi, ncut_sol, ref_ncut, sil_sol, ref_sil, signals, thresholds):
                return False

        return True
    except Exception:
        return False
