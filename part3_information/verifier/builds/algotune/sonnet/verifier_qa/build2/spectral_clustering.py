"""Validator for the spectral_clustering task (numpy + scipy + scikit-learn metrics).

True labels are not available, so the answer is graded against a deterministic spectral reference built here
(top-k eigenvectors of the normalised affinity D^-1/2 S D^-1/2, i.e. the bottom-k of the normalised Laplacian, of the
similarity clipped to [0, 1] with zero diagonal; rows normalised; farthest-first initialisation; 15 Lloyd iterations)
and by structural quality measures (Ncut, within/between similarity margin, top-10% pair agreement, silhouette on
sqrt(1 - S), weighted modularity).  See DECISIONS.md for the exact thresholds.

Only solution['labels'] is read.  Labels must be non-negative integers (integral floats are cast); with n > k >= 2 they
must use exactly k distinct values, k = 1 -> one value, n <= k -> n distinct values.
"""
import warnings

import numpy as np

# thresholds: (normal graph, weak-signal graph)
_AGREE = (0.65, 0.50)       # ARI / NMI against the reference
_NCUT_SLACK = (0.10, 0.20)  # Ncut <= ref + slack  (alternative to agreement)
_MARGIN = (0.05, 0.02)      # mean within - mean between similarity
_PAIR = (0.60, 0.50)        # same-cluster rate among the top-10% most similar pairs
_SIL = (0.06, -0.02)        # silhouette on sqrt(1 - S)
_MOD = (0.04, -0.02)        # weighted modularity
_FLOOR_NCUT = (0.18, 0.35)  # Ncut <= ref + floor
_FLOOR_SIL = (0.10, 0.20)   # silhouette >= ref silhouette - floor
_SHORTCUT_CLOSE = 0.90      # ARI with a shortcut pattern above which the labels count as "close to" it


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _labels(x, n):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in 'iu':
        v = a.astype(np.int64)
    elif a.dtype.kind == 'f':
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        v = a.astype(np.int64)
    else:
        return None
    if n and v.min() < 0:
        return None
    return v


def _codes(lab):
    _, inv = np.unique(lab, return_inverse=True)
    return inv.astype(np.int64)


def _onehot(codes, k):
    from scipy import sparse
    n = len(codes)
    return sparse.csr_matrix((np.ones(n), (np.arange(n), codes)), shape=(n, k))


def _same_partition(a, b):
    ca, cb = _codes(a), _codes(b)
    na, nb = ca.max() + 1, cb.max() + 1
    if na != nb:
        return False
    joint = np.unique(ca * nb + cb)
    return len(joint) == na


def _ari(a, b):
    from sklearn.metrics import adjusted_rand_score
    return float(adjusted_rand_score(a, b))


def _nmi(a, b):
    from sklearn.metrics import normalized_mutual_info_score
    return float(normalized_mutual_info_score(a, b))


class _Graph(object):
    def __init__(self, S_raw):
        S = np.array(S_raw, dtype=np.float64)
        S = 0.5 * (S + S.T)
        S = np.clip(S, 0.0, 1.0)
        self.S_diag = S.copy()          # similarity including its diagonal (used for silhouette distances)
        np.fill_diagonal(S, 0.0)
        self.S = S
        self.n = S.shape[0]
        self.deg = S.sum(axis=1)
        self.total = float(S.sum())
        n = self.n
        # silhouette distance matrix sqrt(1 - S) with zero diagonal
        D = np.sqrt(np.maximum(1.0 - self.S_diag, 0.0))
        np.fill_diagonal(D, 0.0)
        self.D = D
        iu = np.triu_indices(n, 1)
        self.pair_vals = S[iu]
        self.pair_i, self.pair_j = iu
        self._top_pairs = None

    def top_pairs(self):
        """Indices (into the pair arrays) of the top-10% most similar pairs; ties broken by position."""
        if self._top_pairs is None:
            P = len(self.pair_vals)
            t = max(1, int(np.ceil(0.1 * P)))
            vals = self.pair_vals
            if t >= P:
                self._top_pairs = np.arange(P)
            else:
                thr = np.partition(vals, P - t)[P - t]
                gt = np.nonzero(vals > thr)[0]
                need = t - len(gt)
                eq = np.nonzero(vals == thr)[0][:need]
                self._top_pairs = np.concatenate([gt, eq])
        return self._top_pairs

    def is_weak(self, k):
        """Weak-signal graph: flat off-diagonal values, tiny eigengap or disconnected."""
        n = self.n
        if len(self.pair_vals) and float(np.std(self.pair_vals)) < 1e-3:
            return True
        # connectivity
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import connected_components
        ncomp, _ = connected_components(csr_matrix(self.S > 0), directed=False)
        if ncomp > 1:
            return True
        mu = self.eig_top(k + 1)[0]
        if len(mu) > k and (mu[-k] - mu[-k - 1]) < 0.01:
            return True
        return False

    def eig_top(self, m):
        """Largest m eigenpairs (ascending) of D^-1/2 S D^-1/2."""
        from scipy.linalg import eigh
        n = self.n
        m = min(m, n)
        dinv = np.where(self.deg > 0, 1.0 / np.sqrt(np.maximum(self.deg, 1e-300)), 0.0)
        M = self.S * dinv[:, None] * dinv[None, :]
        M = 0.5 * (M + M.T)
        w, V = eigh(M, subset_by_index=[n - m, n - 1])
        return w, V


def _reference_labels(g, k):
    """Deterministic spectral reference clustering with exactly the recipe fixed by the task owner."""
    n = g.n
    w, V = g.eig_top(k)
    Y = V[:, -k:]
    nr = np.linalg.norm(Y, axis=1, keepdims=True)
    Y = Y / np.maximum(nr, 1e-12)
    # farthest-first initialisation (first centre: highest degree, ties -> lowest index)
    first = int(np.argmax(g.deg))
    centers = [first]
    mind = np.sum((Y - Y[first]) ** 2, axis=1)
    for _ in range(1, k):
        nxt = int(np.argmax(mind))
        centers.append(nxt)
        mind = np.minimum(mind, np.sum((Y - Y[nxt]) ** 2, axis=1))
    C = Y[centers].copy()
    lab = np.zeros(n, dtype=np.int64)
    for _ in range(15):
        d2 = (np.sum(Y * Y, axis=1)[:, None] + np.sum(C * C, axis=1)[None, :] - 2.0 * (Y @ C.T))
        lab = np.argmin(d2, axis=1)
        for c in range(k):
            m = lab == c
            if np.any(m):
                C[c] = Y[m].mean(axis=0)
    return lab


def _silhouette(D, lab):
    codes = _codes(lab)
    k = int(codes.max()) + 1
    n = len(codes)
    if k < 2 or k > n - 1:
        return 0.0
    H = _onehot(codes, k)
    sums = D @ H.toarray()  # n x k : sum of distances from every point to each cluster
    cnt = np.asarray(H.sum(axis=0)).ravel()
    own = sums[np.arange(n), codes]
    a = np.where(cnt[codes] > 1, own / np.maximum(cnt[codes] - 1, 1), 0.0)
    other = sums / np.maximum(cnt, 1)[None, :]
    other[np.arange(n), codes] = np.inf
    b = other.min(axis=1)
    s = (b - a) / np.maximum(np.maximum(a, b), 1e-300)
    s = np.where(cnt[codes] > 1, s, 0.0)
    return float(np.mean(s))


def _metrics(g, lab):
    S = g.S
    n = g.n
    codes = _codes(lab)
    k = int(codes.max()) + 1
    H = _onehot(codes, k)
    Hd = H.toarray()
    SH = S @ Hd                       # n x k
    M = Hd.T @ SH                     # k x k  block sums of S (ordered pairs)
    within = np.diag(M).copy()
    vol = M.sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        ncut = float(np.sum(np.where(vol > 0, 1.0 - within / np.where(vol > 0, vol, 1.0), 0.0)))
    cnt = Hd.sum(axis=0)
    same_pairs = float(np.sum(cnt * (cnt - 1)))
    all_pairs = float(n * (n - 1))
    within_sum = float(within.sum())
    between_sum = g.total - within_sum
    between_pairs = all_pairs - same_pairs
    mean_w = within_sum / same_pairs if same_pairs > 0 else 0.0
    mean_b = between_sum / between_pairs if between_pairs > 0 else 0.0
    margin = mean_w - mean_b
    tp = g.top_pairs()
    pair_rate = float(np.mean(codes[g.pair_i[tp]] == codes[g.pair_j[tp]])) if len(tp) else 0.0
    sil = _silhouette(g.D, lab)
    if g.total > 0:
        mod = float((within.sum() - np.sum(vol * vol) / g.total) / g.total)
    else:
        mod = 0.0
    return {'ncut': ncut, 'margin': margin, 'pair': pair_rate, 'sil': sil, 'mod': mod}


def _signals(m, w):
    return (int(m['margin'] >= _MARGIN[w]) + int(m['pair'] >= _PAIR[w]) + int(m['sil'] >= _SIL[w]) + int(m['mod'] >= _MOD[w]))


def _argmax_window_match(g, S_given, lab, k):
    """True if the labelling equals argmax over a contiguous window of k columns (first k columns included)."""
    n = g.n
    if n <= k:
        return False
    Sg = np.array(S_given, dtype=np.float64)
    variants = [Sg, g.S]
    rows = np.arange(n) if n <= 400 else np.linspace(0, n - 1, 400).astype(np.int64)
    for M in variants:
        sub = M[rows]
        for w0 in range(0, n - k + 1):
            cand = np.argmax(sub[:, w0:w0 + k], axis=1)
            if not _same_partition(lab[rows], cand):
                continue
            if len(rows) == n or _same_partition(lab, np.argmax(M[:, w0:w0 + k], axis=1)):
                return True
    return False


def _shortcut_patterns(g, k):
    n = g.n
    idx = np.arange(n)
    pats = [idx % k, (idx * k) // n]
    order = np.argsort(g.deg, kind='stable')
    q = np.empty(n, dtype=np.int64)
    q[order] = (np.arange(n) * k) // n
    pats.append(q)
    return pats


def _check(problem, solution):
    S_given = problem['similarity_matrix']
    k = int(problem['n_clusters'])
    S0 = np.array(S_given, dtype=np.float64)
    if S0.ndim != 2 or S0.shape[0] != S0.shape[1] or S0.shape[0] == 0 or not np.all(np.isfinite(S0)):
        return False
    n = S0.shape[0]
    if k < 1:
        return False
    if not isinstance(solution, dict):
        return False
    lab = _labels(dict.get(solution, 'labels'), n)
    if lab is None:
        return False
    nd = len(np.unique(lab))
    if n <= k:
        return nd == n
    if k == 1:
        return nd == 1
    if nd != k:
        return False
    g = _Graph(S0)
    weak = g.is_weak(k)
    w = 1 if weak else 0
    m = _metrics(g, lab)
    try:
        ref = _reference_labels(g, k)
        if len(np.unique(ref)) < 2:
            raise ValueError('degenerate reference')
        rm = _metrics(g, ref)
    except Exception:
        ref = None
    if ref is None:
        # no reference: need >= 3 structural signals on a non-weak graph
        return (not weak) and _signals(m, 0) >= 3
    ari, nmi = _ari(lab, ref), _nmi(lab, ref)
    agree = (ari >= _AGREE[w]) or (nmi >= _AGREE[w])
    full_agree = (ari >= _AGREE[w]) and (nmi >= _AGREE[w])
    ncut_ok = m['ncut'] <= rm['ncut'] + _NCUT_SLACK[w]
    floors = (m['ncut'] <= rm['ncut'] + _FLOOR_NCUT[w]) and (m['sil'] >= rm['sil'] - _FLOOR_SIL[w])
    nsig = _signals(m, w)
    if not ((agree or ncut_ok) and floors and nsig >= 1):
        return False
    # shortcut patterns.  Labels equal to an argmax over a contiguous window of k columns (the first k columns being
    # the commonest case) are rejected outright, except when the labelling is as good as the reference: on
    # block-structured graphs the argmax-window partition IS a correct clustering, and a legitimate solver must not be
    # rejected for finding it (either the reference partition itself, or an equally cheap cut: Ncut within 0.02).
    if _argmax_window_match(g, S_given, lab, k):
        if not ((ari >= 0.99 and nmi >= 0.99) or m['ncut'] <= rm['ncut'] + 0.02):
            return False
    close = False
    for pat in _shortcut_patterns(g, k):
        if len(np.unique(pat)) >= 2 and _ari(lab, pat) >= _SHORTCUT_CLOSE:
            close = True
            break
    if close and not (full_agree and floors and nsig >= 2):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
