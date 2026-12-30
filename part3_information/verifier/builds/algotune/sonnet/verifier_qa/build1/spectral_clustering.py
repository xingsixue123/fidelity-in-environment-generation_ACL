"""Solution validator for the `spectral_clustering` task: is_solution(problem, solution) -> bool (never raises)."""
# ======================================================================================================
# Common helpers (identical in every validator file; each file is self-contained).
#
# Policy for untrusted solver output: only plain builtin containers (dict, list, tuple), builtin
# scalars (int, float, bool, complex, str, bytes) and *exact* numpy ndarrays / numpy scalars are
# accepted.  ndarray subclasses, dict subclasses, lazy wrappers, generators, objects with
# __array__/__float__/__getitem__ tricks ... are rejected, so that no work can be deferred into the
# (untimed) validator and nothing can lie about its own contents.  Output of every helper is a fresh
# private numpy array, so the validator never mutates `problem` or `solution`.
# ======================================================================================================
import math
import warnings

import numpy as np

_KIND_CACHE = {}
_DTYPE_KINDS = {'b': 'b', 'i': 'iu', 'f': 'f', 'c': 'c'}


def _scalar_kind(t):
    """Kind of an allowed plain scalar *type*: b(ool) i(nt) f(loat) c(omplex) s(tr) n(one), else None."""
    r = _KIND_CACHE.get(t, 0)
    if r != 0:
        return r
    if t is bool:
        r = 'b'
    elif t is int:
        r = 'i'
    elif t is float:
        r = 'f'
    elif t is complex:
        r = 'c'
    elif t is str:
        r = 's'
    elif t is type(None):
        r = 'n'
    else:
        r = None
        try:
            if issubclass(t, np.generic) and t.__module__ == 'numpy':
                r = {'b': 'b', 'i': 'i', 'u': 'i', 'f': 'f', 'c': 'c'}.get(np.dtype(t).kind)
        except Exception:
            r = None
    _KIND_CACHE[t] = r
    return r


def _check_nested(x, kinds):
    """Raise ValueError unless x is a (nested) plain list/tuple/ndarray whose leaves have allowed kinds."""
    t = type(x)
    if t is np.ndarray:
        ok = ''.join(_DTYPE_KINDS[k] for k in kinds if k in _DTYPE_KINDS)
        if x.dtype.kind not in ok:
            raise ValueError('bad dtype')
        return
    if t is list or t is tuple:
        if len(x) == 0:
            return
        if all(_scalar_kind(u) in kinds for u in set(map(type, x))):
            return
        for e in x:
            te = type(e)
            if te is list or te is tuple or te is np.ndarray:
                _check_nested(e, kinds)
            elif _scalar_kind(te) not in kinds:
                raise ValueError('bad leaf')
        return
    if _scalar_kind(t) in kinds:
        return
    raise ValueError('bad type')


def _arr(x, kinds, dtype, ndim=None, shape=None):
    kinds = frozenset(kinds)
    _check_nested(x, kinds)
    a = np.array(x, dtype=dtype)
    if ndim is not None and a.ndim != ndim:
        raise ValueError('bad ndim')
    if shape is not None and a.shape != tuple(shape):
        raise ValueError('bad shape')
    return a


def _farr(x, ndim=None, shape=None, finite=True, bools=False):
    """Float64 copy of a nested numeric structure (ints/floats, optionally bools)."""
    a = _arr(x, 'ifb' if bools else 'if', np.float64, ndim, shape)
    if finite and not np.isfinite(a).all():
        raise ValueError('non-finite')
    return a


def _carr(x, ndim=None, shape=None, finite=True, strings=False):
    """Complex128 copy (numpy's complex conversion; optionally also strings such as '1+2j')."""
    a = _arr(x, 'ifbc' + ('s' if strings else ''), np.complex128, ndim, shape)
    if finite and not np.isfinite(a).all():
        raise ValueError('non-finite')
    return a


def _iarr(x, ndim=None, shape=None, integral_floats=False):
    """int64 copy.  Exact integers only, unless integral_floats (then finite integral floats are cast)."""
    if integral_floats:
        a = _farr(x, ndim, shape)
        r = np.rint(a)
        if a.size and (not (r == a).all() or np.abs(r).max() > 2.0 ** 53):
            raise ValueError('not integral')
        return r.astype(np.int64)
    a = _arr(x, 'i', np.int64, ndim, shape)
    return a


def _dict(sol, *keys):
    """Return sol if it is an exact dict containing all keys, else raise."""
    if type(sol) is not dict:
        raise ValueError('not a dict')
    for k in keys:
        if k not in sol:
            raise ValueError('missing key ' + str(k))
    return sol


def _run(check, problem, solution):
    """Never raises; deterministic wrapper around check(problem, solution).  BLAS/OpenMP are limited to one thread
    (reproducible reductions, and no oversubscription slow-downs on busy machines) when threadpoolctl is present."""
    try:
        try:
            from threadpoolctl import threadpool_limits
            ctx = threadpool_limits(limits=1)
        except Exception:
            import contextlib
            ctx = contextlib.nullcontext()
        with ctx, warnings.catch_warnings(), np.errstate(all='ignore'):
            warnings.simplefilter('ignore')
            return bool(check(problem, solution))
    except Exception:
        return False


# ======================================================================================================
# Task specific validator
# ======================================================================================================
# ---- thresholds (strict / weak-signal graphs) ----
_STRICT = dict(agree=0.65, ncut_margin=0.10, margin=0.05, pair=0.60, sil=0.06, mod=0.04, floor_ncut=0.18, floor_sil=0.10)
_WEAK = dict(agree=0.50, ncut_margin=0.20, margin=0.02, pair=0.50, sil=-0.02, mod=-0.02, floor_ncut=0.35, floor_sil=0.20)


def _contingency(a, b):
    _, ai = np.unique(a, return_inverse=True)
    _, bi = np.unique(b, return_inverse=True)
    ka, kb = int(ai.max()) + 1, int(bi.max()) + 1
    return np.bincount(ai * kb + bi, minlength=ka * kb).reshape(ka, kb).astype(np.float64)


def _ari(a, b):
    c = _contingency(a, b)
    n = c.sum()
    comb = lambda v: float((v * (v - 1) / 2.0).sum())
    sc, sa, sb = comb(c), comb(c.sum(axis=1)), comb(c.sum(axis=0))
    tot = n * (n - 1) / 2.0
    if tot == 0:
        return 1.0
    exp = sa * sb / tot
    mx = (sa + sb) / 2.0
    if mx == exp:
        return 1.0
    return (sc - exp) / (mx - exp)


def _nmi(a, b):
    c = _contingency(a, b)
    n = c.sum()
    pa, pb = c.sum(axis=1) / n, c.sum(axis=0) / n
    ha = -float(np.sum(pa[pa > 0] * np.log(pa[pa > 0])))
    hb = -float(np.sum(pb[pb > 0] * np.log(pb[pb > 0])))
    if ha == 0.0 and hb == 0.0:
        return 1.0
    pj = c / n
    nz = pj > 0
    mi = float(np.sum(pj[nz] * np.log(pj[nz] / np.outer(pa, pb)[nz])))
    return mi / max((ha + hb) / 2.0, 1e-300)


def _onehot(labels):
    _, inv = np.unique(labels, return_inverse=True)
    H = np.zeros((labels.shape[0], int(inv.max()) + 1))
    H[np.arange(labels.shape[0]), inv] = 1.0
    return H


def _ncut(W, deg, labels):
    H = _onehot(labels)
    B = H.T @ W @ H
    vol = H.T @ deg
    within = np.diag(B)
    ok = vol > 0
    return float(np.sum((vol[ok] - within[ok]) / vol[ok]))


def _silhouette(Dm, labels):
    from sklearn.metrics import silhouette_score
    return float(silhouette_score(Dm, labels, metric='precomputed'))


def _signals(W, deg, Dm, labels, iu, ju, order, cfg):
    """Structural quality signals -> (list of bools [margin, pair rate, silhouette, modularity], silhouette)."""
    n = labels.shape[0]
    H = _onehot(labels)
    B = H.T @ W @ H
    sizes = H.sum(axis=0)
    within_sum = float(np.trace(B))
    total = float(W.sum())
    n_within = float(np.sum(sizes * (sizes - 1)))
    n_between = float(n * (n - 1)) - n_within
    if n_within > 0 and n_between > 0:
        margin = within_sum / n_within - (total - within_sum) / n_between
    else:
        margin = -np.inf
    top = order
    pair_rate = float(np.mean(labels[iu[top]] == labels[ju[top]])) if top.size else 0.0
    sil = _silhouette(Dm, labels)
    vol = H.T @ deg
    if total > 0:
        mod = float(np.sum(np.diag(B) / total - (vol / total) ** 2))
    else:
        mod = 0.0
    sig = [margin >= cfg['margin'], pair_rate >= cfg['pair'], sil >= cfg['sil'], mod >= cfg['mod']]
    return sig, sil


def _reference_family(W, deg, k):
    """Deterministic spectral references: top-k eigenvectors of the normalised affinity D^-1/2 W D^-1/2 (= smallest
    of the normalised Laplacian), row normalisation, farthest-first initialisation, 15 Lloyd iterations.  The owner
    does not fix the first farthest-first centre, so three deterministic choices are used (highest degree, vertex 0,
    lowest degree); an answer is judged against the best-matching member.  Returns (list of labels, eigengap)."""
    import scipy.linalg
    n = W.shape[0]
    dinv = np.where(deg > 0, 1.0 / np.sqrt(np.maximum(deg, 1e-300)), 0.0)
    M = dinv[:, None] * W * dinv[None, :]
    M = (M + M.T) / 2.0
    lam, vec = scipy.linalg.eigh(M, subset_by_index=[n - k - 1, n - 1])
    gap = float(lam[-k] - lam[-k - 1])
    Y = vec[:, -k:]
    nr = np.linalg.norm(Y, axis=1, keepdims=True)
    Y = Y / np.maximum(nr, 1e-12)
    y2 = (Y ** 2).sum(axis=1)
    refs = []
    seen = set()
    for first in (int(np.argmax(deg)), 0, int(np.argmin(deg))):
        if first in seen:
            continue
        seen.add(first)
        centers = [first]
        dmin = np.sum((Y - Y[first]) ** 2, axis=1)
        for _ in range(1, k):
            nxt = int(np.argmax(dmin))
            centers.append(nxt)
            dmin = np.minimum(dmin, np.sum((Y - Y[nxt]) ** 2, axis=1))
        C = Y[centers].copy()
        lab = np.zeros(n, dtype=np.int64)
        for _ in range(15):
            d2 = y2[:, None] - 2.0 * Y @ C.T + (C ** 2).sum(axis=1)[None, :]
            lab = np.argmin(d2, axis=1)
            for c in range(k):
                m = lab == c
                if m.any():
                    C[c] = Y[m].mean(axis=0)
        refs.append(lab)
    return refs, gap


def _window_scan(S, labels, k):
    """Argmax-over-a-k-column-window shortcut (the first k columns are the window a = 0).
    Returns (literal, partition):
      literal   = the label *values* reproduce argmax(S[:, 0:k]) (first k columns), or argmax(S[:, a:a+k]) + a
                  (absolute column ids >= k of a contiguous window) for (almost) all samples  -> rejected outright;
      partition = the labelling is (nearly) the same partition as the argmax over the first k columns."""
    n = S.shape[0]
    kl = np.unique(labels).shape[0]
    wl = np.argmax(S[:, :k], axis=1)
    literal = bool((labels == wl).mean() >= 0.98)
    partition = bool(np.bincount(wl, minlength=k).astype(bool).sum() == kl and _ari(labels, wl) >= 0.9)
    if not literal:
        lo = int(labels.min())
        for a in range(k, min(n - k, lo) + 1):          # only ids that cannot be mistaken for 0..k-1 / 1..k labels
            wa = np.argmax(S[:, a:a + k], axis=1) + a
            if (labels == wa).mean() >= 0.98:
                literal = True
                break
    return literal, partition


def _check(problem, solution):
    S = np.array(problem['similarity_matrix'], dtype=np.float64)
    k = int(problem['n_clusters'])
    if S.ndim != 2 or S.shape[0] != S.shape[1] or S.shape[0] == 0 or k < 1 or not np.isfinite(S).all():
        return False
    n = S.shape[0]
    sol = _dict(solution, 'labels')                                  # 'n_clusters' in the output is not needed
    labels = _iarr(sol['labels'], ndim=1, shape=(n,), integral_floats=True)
    if labels.min() < 0:
        return False
    distinct = int(np.unique(labels).shape[0])
    if n <= k:
        return distinct == n
    if k == 1:
        return distinct == 1
    if distinct != k:
        return False

    # ----- graph quantities -----
    Sc = np.clip(S, 0.0, 1.0)
    W = Sc.copy()
    W = (W + W.T) / 2.0
    np.fill_diagonal(W, 0.0)
    deg = W.sum(axis=1)
    Dm = np.sqrt(1.0 - np.clip((Sc + Sc.T) / 2.0, 0.0, 1.0))
    np.fill_diagonal(Dm, 0.0)
    off = W[~np.eye(n, dtype=bool)]
    std = float(off.std())
    import scipy.sparse
    import scipy.sparse.csgraph
    ncomp = scipy.sparse.csgraph.connected_components(scipy.sparse.csr_matrix(W > 0), directed=False)[0]
    refs = None
    gap = 1.0
    try:
        refs, gap = _reference_family(W, deg, k)
    except Exception:
        refs = None
    weak = bool(std < 1e-3 or gap < 0.01 or ncomp > 1)
    cfg = _WEAK if weak else _STRICT

    iu, ju = np.triu_indices(n, 1)
    vals = W[iu, ju]
    m = max(1, int(math.ceil(0.1 * vals.shape[0])))
    order = np.argpartition(-vals, m - 1)[:m] if vals.shape[0] > m else np.arange(vals.shape[0])

    sig, sil = _signals(W, deg, Dm, labels, iu, ju, order, cfg)
    nsig = int(sum(sig))
    if refs is None:
        # no reference available: three structural signals on a non-weak graph
        return bool((not weak) and nsig >= 3)

    # ----- shortcut patterns -----
    literal, win_partition = _window_scan(S, labels, k)
    if literal:                                                      # argmax over the first k / a window of k columns
        return False
    idx = np.arange(n)
    rank = np.empty(n, dtype=np.int64)
    rank[np.argsort(deg, kind='stable')] = idx
    patterns = [(idx * k) // n, idx % k, (rank * k) // n]
    close = win_partition or any(_ari(labels, p) >= 0.9 for p in patterns)

    # ----- agreement with the reference (best-matching member of the reference family) -----
    th = cfg['agree']
    need = 2 if close else 1
    if nsig < need:
        return False
    nc = _ncut(W, deg, labels)
    for ref in refs:
        ari = _ari(labels, ref)
        nmi = _nmi(labels, ref)
        nc_ref = _ncut(W, deg, ref)
        near = nc <= nc_ref + cfg['ncut_margin']
        if close:
            agree = (ari >= th) and (nmi >= th) and near          # full reference agreement
        else:
            agree = (ari >= th) or (nmi >= th) or near
        if not agree:
            continue
        try:
            sil_ref = _silhouette(Dm, ref) if np.unique(ref).shape[0] >= 2 else -1.0
        except Exception:
            sil_ref = -1.0
        if nc <= nc_ref + cfg['floor_ncut'] and sil >= sil_ref - cfg['floor_sil']:
            return True
    return False


def is_solution(problem, solution) -> bool:
    return _run(_check, problem, solution)
