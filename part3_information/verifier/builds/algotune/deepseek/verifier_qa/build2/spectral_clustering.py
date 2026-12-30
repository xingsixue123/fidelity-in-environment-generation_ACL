"""Validator for the spectral clustering task."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import (adjusted_rand_score, normalized_mutual_info_score,
                             silhouette_score)


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _canon(labels):
    mapping = {}
    out = []
    for v in labels:
        v = int(v)
        if v not in mapping:
            mapping[v] = len(mapping)
        out.append(mapping[v])
    return np.asarray(out, dtype=np.int64)


def _spectral_reference(S, k):
    n = S.shape[0]
    if n == 0:
        return np.zeros(0, dtype=np.int64), np.zeros(0), np.zeros((0, 0))
    d = S.sum(axis=1)
    inv = np.zeros(n, dtype=float)
    positive = d > 0
    inv[positive] = 1.0 / np.sqrt(d[positive])
    L = np.eye(n) - (inv[:, None] * S * inv[None, :])
    try:
        eigvals, eigvecs = np.linalg.eigh(L)
    except Exception:
        return None
    kk = min(k, n)
    if kk <= 0:
        return np.zeros(n, dtype=np.int64), eigvals, np.zeros((n, 0))
    emb = np.array(eigvecs[:, :kk], dtype=float, copy=True)
    norms = np.linalg.norm(emb, axis=1)
    norms[norms < 1e-12] = 1.0
    emb = emb / norms[:, None]

    centers = [emb[0].copy()]
    for _ in range(1, kk):
        centers_arr = np.asarray(centers)
        dist = np.min(np.sum((emb[:, None, :] - centers_arr[None, :, :]) ** 2, axis=2),
                      axis=1)
        centers.append(emb[int(np.argmax(dist))].copy())
    centers = np.asarray(centers)
    labels = np.zeros(n, dtype=np.int64)
    for _ in range(15):
        dist = np.sum((emb[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(dist, axis=1).astype(np.int64)
        new_centers = centers.copy()
        for c in range(kk):
            mask = labels == c
            if np.any(mask):
                new_centers[c] = emb[mask].mean(axis=0)
        centers = new_centers
    return labels, eigvals, emb


def _metrics(S, labels):
    n = S.shape[0]
    labels = np.asarray(labels, dtype=np.int64)
    d = S.sum(axis=1)
    m2 = float(d.sum())
    ncut = 0.0
    for c in np.unique(labels):
        mask = labels == c
        vol = float(d[mask].sum())
        cut = float(S[np.ix_(mask, ~mask)].sum())
        ncut += cut / vol if vol > 0 else 1e6

    iu = np.triu_indices(n, k=1)
    vals = S[iu]
    if vals.size:
        same = labels[iu[0]] == labels[iu[1]]
        within = float(vals[same].mean()) if np.any(same) else 0.0
        between = float(vals[~same].mean()) if np.any(~same) else 0.0
        margin = within - between
        q = max(1, int(0.1 * vals.size))
        top = np.argsort(-vals, kind='stable')[:q]
        pair_rate = float(np.mean(same[top]))
    else:
        margin = 0.0
        pair_rate = 0.0
    if n <= 1:
        margin = 0.0
        pair_rate = 0.0

    D = np.sqrt(np.clip(1.0 - S, 0.0, 1.0))
    np.fill_diagonal(D, 0.0)
    if n > 1 and len(np.unique(labels)) > 1:
        try:
            sil = float(silhouette_score(D, labels, metric='precomputed'))
        except Exception:
            sil = -1.0
    else:
        sil = 0.0

    if m2 > 0:
        mod = 0.0
        for c in np.unique(labels):
            mask = labels == c
            mod += float(S[np.ix_(mask, mask)].sum()) / m2
            mod -= (float(d[mask].sum()) / m2) ** 2
    else:
        mod = 0.0
    return ncut, margin, pair_rate, sil, mod


def _window_shortcut(S, labels, k):
    """Return True if labels reproduce an argmax over a k-column window."""
    n = S.shape[0]
    if k < 2 or k > n:
        return False
    label_arr = np.asarray(labels, dtype=np.int64)
    starts = range(0, n - k + 1)
    # Avoid pathological work on very large inputs: the spectral decomposition is
    # already cubic, so testing all windows is normally cheap.
    for c in starts:
        block = S[:, c:c + k]
        if block.shape[1] != k:
            continue
        raw = np.argmax(block, axis=1).astype(np.int64)
        if np.array_equal(_canon(label_arr), _canon(raw)):
            return True
        shifted = raw + c
        if np.array_equal(_canon(label_arr), _canon(shifted)):
            return True
    return False


def _other_shortcut(S, labels, emb, k):
    n = S.shape[0]
    label_arr = np.asarray(labels, dtype=np.int64)
    canon = _canon(label_arr)
    patterns = []
    if n > 0 and k > 0:
        patterns.append(np.floor(np.arange(n) * k / float(n)).astype(np.int64))
        patterns.append((np.arange(n) % k).astype(np.int64))
        patterns.append(np.minimum(np.arange(n), k - 1).astype(np.int64))
    if n > 0 and S.shape[1] > 0:
        patterns.append(np.argmax(S, axis=1).astype(np.int64))
    if emb is not None and emb.ndim == 2 and emb.shape[1] > 0:
        patterns.append(np.argmax(emb, axis=1).astype(np.int64))
    for pat in patterns:
        if pat.shape == label_arr.shape and np.array_equal(canon, _canon(pat)):
            return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        S_raw = problem['similarity_matrix']
        k = int(problem['n_clusters'])
        if not _is_seq(S_raw) or k < 1:
            return False
        S = np.asarray(S_raw, dtype=float)
        if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)):
            return False
        S = np.clip(S, 0.0, 1.0)
        np.fill_diagonal(S, 0.0)
        n = S.shape[0]

        if not isinstance(solution, dict) or 'labels' not in solution:
            return False
        raw = solution['labels']
        if not _is_seq(raw):
            return False
        raw_list = list(raw)
        if len(raw_list) != n:
            return False
        labels_list = []
        for v in raw_list:
            if isinstance(v, (bool, np.bool_)):
                return False
            if not isinstance(v, (int, float, np.integer, np.floating)):
                return False
            try:
                fv = float(v)
            except Exception:
                return False
            if not np.isfinite(fv):
                return False
            iv = int(round(fv))
            if abs(fv - iv) > 1e-9:
                return False
            if iv < 0:
                return False
            labels_list.append(iv)
        labels = np.asarray(labels_list, dtype=np.int64)

        distinct = len(np.unique(labels))
        if n > k:
            if distinct != k:
                return False
        elif k == 1:
            if distinct != 1:
                return False
        else:
            if distinct != n:
                return False

        # Structural shortcut detection.
        if _window_shortcut(S, labels, k):
            return False

        ref = _spectral_reference(S, k)
        off_diag = S[~np.eye(n, dtype=bool)] if n > 0 else np.zeros(0)
        std_sim = float(np.std(off_diag)) if off_diag.size else 0.0
        disconnected = False
        if n > 1:
            try:
                ncomp, _ = connected_components(csr_matrix(S > 0), directed=False)
                disconnected = ncomp > 1
            except Exception:
                disconnected = False

        if ref is None:
            if std_sim < 1e-3 or disconnected:
                return False
            # No reference: require at least three structural signals on a non-weak graph.
            _, margin, pair_rate, sil, mod = _metrics(S, labels)
            signals = [margin >= 0.05, pair_rate >= 0.60, sil >= 0.06, mod >= 0.04]
            return sum(bool(x) for x in signals) >= 3

        ref_labels, eigvals, emb = ref
        if k < n:
            gap = float(eigvals[k] - eigvals[k - 1])
        else:
            gap = 0.0
        weak = (std_sim < 1e-3) or (gap < 0.01) or disconnected
        if weak:
            ari_thr = 0.50
            ncut_slack = 0.20
            margin_thr = 0.02
            pair_thr = 0.50
            sil_thr = -0.02
            mod_thr = -0.02
            floor_ncut = 0.35
            floor_sil = 0.20
        else:
            ari_thr = 0.65
            ncut_slack = 0.10
            margin_thr = 0.05
            pair_thr = 0.60
            sil_thr = 0.06
            mod_thr = 0.04
            floor_ncut = 0.18
            floor_sil = 0.10

        ari = float(adjusted_rand_score(ref_labels, labels))
        nmi = float(normalized_mutual_info_score(ref_labels, labels))
        ncut, margin, pair_rate, sil, mod = _metrics(S, labels)
        ref_ncut, _, _, ref_sil, _ = _metrics(S, ref_labels)
        signals = [margin >= margin_thr, pair_rate >= pair_thr,
                   sil >= sil_thr, mod >= mod_thr]
        floors = (ncut <= ref_ncut + floor_ncut) and (sil >= ref_sil - floor_sil)
        main = (ari >= ari_thr) or (nmi >= ari_thr) or (ncut <= ref_ncut + ncut_slack)

        # A small set of further obvious shortcuts only passes with exact reference
        # agreement, the quality floors, and at least two structural signals.
        if _other_shortcut(S, labels, emb, k):
            full_agreement = np.array_equal(_canon(labels), _canon(ref_labels))
            return bool(full_agreement and floors and sum(bool(x) for x in signals) >= 2)

        return bool(main and any(signals) and floors)
    except Exception:
        return False
