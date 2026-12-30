"""Validator for task `spectral_clustering`: is_solution(problem, solution) -> bool (see DECISIONS.md)."""
# ----------------------------------------------------------------------------------------------
# Shared hardening helpers (duplicated in every validator file so each file is self-contained).
#   * the solution is first converted to plain python / numpy data by reading the *raw storage* of
#     list / tuple / dict / ndarray objects (subclasses with overridden __getitem__/__iter__/__array__
#     cannot defer work into the validator); any other exotic object is rejected;
#   * validators never mutate `problem` or `solution`, never raise (any exception -> False).
# ----------------------------------------------------------------------------------------------
import math
import types as _types
import warnings

import numpy as _np_real


def _snapshot(mod):
    """Copy of a module namespace taken at import time: later monkeypatching of numpy functions
    (np.allclose = ..., np.linalg.norm = ...) cannot influence the checks below."""
    ns = _types.SimpleNamespace()
    for _k, _v in list(vars(mod).items()):
        if not _k.startswith('__'):
            setattr(ns, _k, _v)
    return ns


np = _snapshot(_np_real)
np.linalg = _snapshot(_np_real.linalg)


class _Bad(Exception):
    pass


_MISSING = object()
_FASTTYPES = {float, int, np.float64, np.float32, np.int64, np.int32, np.int16, np.int8,
              np.uint64, np.uint32, np.uint16, np.uint8}


def _exact_int(x):
    return int.__add__(x, 0)


def _exact_float(x):
    return float.__add__(x, 0.0)


def _clean(x, allow_complex=False, allow_str=False, allow_none=False, _d=0, _budget=None):
    """Return a plain structure (lists / dicts / ndarrays / python scalars) or raise _Bad."""
    if _d > 6:
        raise _Bad("too deep")
    t = type(x)
    if t is float or t is int or t is bool:
        return x
    if isinstance(x, np.ndarray):
        a = np.asarray(x)                       # strips subclasses, reads the raw buffer
        k = a.dtype.kind
        if k in 'biuf' or (k == 'c' and allow_complex) or (k in 'SU' and allow_str):
            return a
        raise _Bad("bad dtype")
    if isinstance(x, np.generic):
        k = x.dtype.kind
        if k in 'biuf' or (k == 'c' and allow_complex):
            return x
        raise _Bad("bad numpy scalar")
    if isinstance(x, int):
        return _exact_int(x)
    if isinstance(x, float):
        return _exact_float(x)
    if isinstance(x, (list, tuple)):
        items = list(list.__iter__(x)) if isinstance(x, list) else list(tuple.__iter__(x))
        ts = set(map(type, items))
        if ts <= _FASTTYPES:
            return items
        return [_clean(e, allow_complex, allow_str, allow_none, _d + 1) for e in items]
    if allow_complex and isinstance(x, complex):
        return complex.__add__(x, 0j)
    if allow_str and isinstance(x, str):
        return str.__str__(x)
    if allow_none and x is None:
        return None
    raise _Bad("unsupported type %s" % t)


def _dget(d, key):
    """Raw dict access (bypasses overridden __getitem__ of dict subclasses)."""
    if not isinstance(d, dict):
        raise _Bad("not a dict")
    v = dict.get(d, key, _MISSING)
    if v is _MISSING:
        raise _Bad("missing key %r" % (key,))
    return v


def _has(d, key):
    return isinstance(d, dict) and dict.get(d, key, _MISSING) is not _MISSING


def _arr(x, kinds='biuf', shape=None, ndim=None, allow_complex=False):
    """Convert to ndarray with a checked dtype kind (strings / None / objects rejected)."""
    a = np.asarray(_clean(x, allow_complex=allow_complex))
    if a.dtype.kind not in kinds:
        raise _Bad("dtype kind %s" % a.dtype.kind)
    if ndim is not None and a.ndim != ndim:
        raise _Bad("ndim")
    if shape is not None and tuple(a.shape) != tuple(shape):
        raise _Bad("shape")
    return a


def _farr(x, shape=None, ndim=None, finite=True):
    a = _arr(x, 'biuf', shape=shape, ndim=ndim).astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise _Bad("non finite")
    return a


def _parr(x, shape=None, ndim=None):
    """float64 array built from the (trusted) problem data."""
    a = np.array(x, dtype=np.float64)
    if shape is not None and tuple(a.shape) != tuple(shape):
        raise _Bad("problem shape")
    if ndim is not None and a.ndim != ndim:
        raise _Bad("problem ndim")
    return a


def _int_index_array(x, integral_floats=False):
    """1-d int64 array from list/ndarray of ints (optionally integral floats); bools rejected."""
    a = np.asarray(_clean(x))
    if a.ndim != 1:
        raise _Bad("ndim")
    k = a.dtype.kind
    if k in 'iu':
        return a.astype(np.int64)
    if k == 'f' and integral_floats:
        if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)) or np.any(np.abs(a) > 2 ** 52):
            raise _Bad("non integral")
        return a.astype(np.int64)
    if a.size == 0:
        return np.zeros(0, dtype=np.int64)
    raise _Bad("not ints")


def _run(check, problem, solution):
    """Run `check` and map every failure to False."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(check(problem, solution))
    except Exception:                    # never raise
        return False
# ----------------------------------------------------------------------------------------------

# spectral_clustering: only `labels` is read.  Own deterministic spectral reference (top-k eigenvectors of the
# normalised affinity D^-1/2 W D^-1/2 of the similarity clipped to [0,1] with zero diagonal, row-normalised,
# farthest-first initialisation, 15 Lloyd iterations); agreement / cut quality / structural signals as described in
# DECISIONS.md.
import scipy.sparse
import scipy.sparse.csgraph

# ----------------------------------------------------------------------------------------------- thresholds
_NORMAL = dict(agree=0.65, ncut_slack=0.10, margin=0.05, pair=0.60, sil=0.06, mod=0.04,
               ncut_floor=0.18, sil_floor=0.10)
_WEAK = dict(agree=0.50, ncut_slack=0.20, margin=0.02, pair=0.50, sil=-0.02, mod=-0.02,
             ncut_floor=0.35, sil_floor=0.20)


def _contingency(a, b):
    ua, ia = np.unique(a, return_inverse=True)
    ub, ib = np.unique(b, return_inverse=True)
    cm = np.bincount(ia * ub.size + ib, minlength=ua.size * ub.size).reshape(ua.size, ub.size).astype(np.float64)
    return cm


def _ari_nmi(a, b):
    n = a.size
    cm = _contingency(a, b)
    comb = lambda x: x * (x - 1.0) / 2.0
    sum_c = comb(cm).sum()
    sa, sb = comb(cm.sum(1)).sum(), comb(cm.sum(0)).sum()
    tot = comb(float(n))
    exp = sa * sb / tot if tot > 0 else 0.0
    mx = 0.5 * (sa + sb)
    ari = 1.0 if mx == exp else (sum_c - exp) / (mx - exp)
    # NMI (arithmetic mean normalisation, as sklearn's default)
    pa, pb = cm.sum(1) / n, cm.sum(0) / n
    pij = cm / n
    nz = pij > 0
    mi = float(np.sum(pij[nz] * (np.log(pij[nz]) - np.log(np.outer(pa, pb)[nz]))))
    ha = -float(np.sum(pa[pa > 0] * np.log(pa[pa > 0])))
    hb = -float(np.sum(pb[pb > 0] * np.log(pb[pb > 0])))
    if ha == 0.0 and hb == 0.0:
        nmi = 1.0
    else:
        nmi = mi / max(0.5 * (ha + hb), 1e-300)
    return float(ari), float(nmi)


def _fast_ari(a, b):
    return _ari_nmi(a, b)[0]


def _farthest_first_lloyd(U, k, iters=15):
    """Deterministic k-means: farthest-first initialisation (first centre = row 0, ties -> lowest index) + Lloyd."""
    n = U.shape[0]
    sq = np.einsum('ij,ij->i', U, U)
    centres = [0]
    dmin = np.maximum(sq + sq[0] - 2.0 * (U @ U[0]), 0.0)
    for _ in range(1, k):
        j = int(np.argmax(dmin))
        centres.append(j)
        dmin = np.minimum(dmin, np.maximum(sq + sq[j] - 2.0 * (U @ U[j]), 0.0))
    C = U[centres].copy()
    lab = np.zeros(n, dtype=np.int64)
    for _ in range(iters):
        D = sq[:, None] + np.einsum('ij,ij->i', C, C)[None, :] - 2.0 * (U @ C.T)
        lab = np.argmin(D, axis=1)
        for j in range(C.shape[0]):
            msk = lab == j
            if msk.any():
                C[j] = U[msk].mean(axis=0)
    return lab


def _reference(S, k):
    """Return (labels, labels2, eigenvalues of the normalised affinity (descending)).
    labels  = the specified reference (top-k eigenvectors of D^-1/2 W D^-1/2, rows normalised);
    labels2 = random-walk variant (eigenvectors scaled by D^-1/2, rows NOT normalised, as sklearn embeds); it is only
              used to make the quality floors robust against the choice of spectral embedding."""
    n = S.shape[0]
    W = np.clip(S, 0.0, 1.0)
    W = (W + W.T) / 2.0
    np.fill_diagonal(W, 0.0)
    d = W.sum(axis=1)
    dis = np.where(d > 0, 1.0 / np.sqrt(np.maximum(d, 1e-300)), 0.0)
    M = (W * dis[:, None]) * dis[None, :]
    import scipy.linalg
    lo = max(0, n - (k + 1))                                       # only the top k+1 eigenpairs are needed
    w, V = scipy.linalg.eigh((M + M.T) / 2.0, subset_by_index=[lo, n - 1])
    order = np.argsort(w)[::-1]
    w = w[order]
    U = V[:, order[:k]]
    nr = np.linalg.norm(U, axis=1, keepdims=True)
    lab1 = _farthest_first_lloyd(U / np.maximum(nr, 1e-12), k)
    lab2 = _farthest_first_lloyd(U * dis[:, None], k)
    return lab1, lab2, w


def _ncut(W, lab):
    tot = 0.0
    for c in np.unique(lab):
        msk = lab == c
        vol = W[msk].sum()
        if vol > 0:
            tot += (vol - W[msk][:, msk].sum()) / vol
    return float(tot)


def _silhouette(D, onehot, sizes):
    """Mean silhouette for a precomputed distance matrix (same convention as sklearn: singleton clusters score 0)."""
    n = D.shape[0]
    sums = D @ onehot                                              # n x k: sum of distances to every cluster
    own = np.argmax(onehot, axis=1)
    idx = np.arange(n)
    own_size = sizes[own]
    a = np.where(own_size > 1, sums[idx, own] / np.maximum(own_size - 1.0, 1.0), 0.0)
    means = sums / np.maximum(sizes[None, :], 1.0)
    means[idx, own] = np.inf
    b = means.min(axis=1)
    s = (b - a) / np.maximum(np.maximum(a, b), 1e-300)
    s = np.where(own_size > 1, s, 0.0)
    return float(np.mean(s))


def _metrics(S, W, Dsil, lab):
    """Structural quality numbers of a labelling."""
    n = lab.size
    uc, inv = np.unique(lab, return_inverse=True)
    kk = uc.size
    out = {}
    out['ncut'] = _ncut(W, lab)
    # mean within - mean between similarity
    onehot = np.zeros((n, kk))
    onehot[np.arange(n), inv] = 1.0
    B = onehot.T @ W @ onehot                              # cluster-pair similarity sums
    sizes = onehot.sum(0)
    within_sum = float(np.trace(B))
    within_cnt = float(np.sum(sizes * (sizes - 1)))
    total_sum = float(B.sum())
    between_sum = total_sum - within_sum
    between_cnt = float(n * (n - 1)) - within_cnt
    if within_cnt > 0 and between_cnt > 0:
        out['margin'] = within_sum / within_cnt - between_sum / between_cnt
    else:
        out['margin'] = -np.inf
    # same-cluster rate of the 10 % most similar pairs
    iu = np.triu_indices(n, 1)
    vals = W[iu]
    m = max(1, int(math.ceil(0.1 * vals.size)))
    if vals.size:
        thr = np.partition(vals, vals.size - m)[vals.size - m]
        sel = vals >= thr
        same = (inv[iu[0]] == inv[iu[1]])
        out['pair'] = float(np.mean(same[sel]))
    else:
        out['pair'] = -np.inf
    # silhouette on sqrt(1 - S)
    out['sil'] = _silhouette(Dsil, onehot, sizes) if 2 <= kk <= n - 1 else -np.inf
    # weighted modularity
    two_m = total_sum
    if two_m > 0:
        vol = B.sum(1)
        out['mod'] = float(np.sum(np.diag(B) / two_m - (vol / two_m) ** 2))
    else:
        out['mod'] = -np.inf
    return out


def _signals(met, T):
    return int(met['margin'] >= T['margin']) + int(met['pair'] >= T['pair']) + int(met['sil'] >= T['sil']) \
        + int(met['mod'] >= T['mod'])


def _literal_shortcut(S, k, lab):
    """Labels literally equal to the landmark shortcut: argmax over the first k columns (labels 0..k-1), or the same
    argmax over a k-column window with absolute column indices as labels.  (Matching *any* relative window literally
    would reject honest clusterings of well separated data for k = 2, 3, so only these canonical forms are rejected
    outright; other index/landmark patterns go through the strict path in `_close_to_pattern`.)"""
    n = S.shape[0]
    if n <= k:
        return False
    if int(lab.max()) <= k - 1 and np.array_equal(lab, np.argmax(S[:, :k], axis=1)):
        return True
    lo, hi = int(lab.min()), int(lab.max())
    if hi - lo == k - 1 and lo + k <= n:
        if np.array_equal(lab, lo + np.argmax(S[:, lo:lo + k], axis=1)):
            return True
    return False


def _close_to_pattern(S, k, lab):
    """Labelling (as a partition) close to a cheap index / landmark pattern: contiguous blocks, round robin,
    argmax over the first k columns."""
    n = S.shape[0]
    pats = [(np.arange(n) * k) // n, np.arange(n) % k, np.argmax(S[:, :k], axis=1)]
    for p in pats:
        if _fast_ari(lab, p) >= 0.9:
            return True
    return False


def _check(problem, solution):
    S = _parr(_dget(problem, 'similarity_matrix'), ndim=2)
    k = _dget(problem, 'n_clusters')
    if S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)):
        return False
    if isinstance(k, bool) or not isinstance(k, (int, np.integer)) or int(k) < 1:
        return False
    k, n = int(k), S.shape[0]
    lab = _int_index_array(_dget(solution, 'labels'), integral_floats=True)      # only 'labels' is read
    if lab.shape[0] != n:
        return False
    if n and lab.min() < 0:
        return False
    nd = np.unique(lab).size
    need = k if n > k else n
    if nd != need:
        return False
    if n <= 1 or k == 1 or n <= k:
        return True                                    # nothing more to grade
    # --- graph, reference and weak-signal detection -------------------------------------------------
    W = np.clip(S, 0.0, 1.0)
    W = (W + W.T) / 2.0
    np.fill_diagonal(W, 0.0)
    ref = ref2 = None
    try:
        ref, ref2, ev = _reference(S, k)
    except Exception:
        ev = None
    off = S[~np.eye(n, dtype=bool)]
    ncomp = scipy.sparse.csgraph.connected_components(scipy.sparse.csr_matrix(W > 0), directed=False)[0]
    gap = float(ev[k - 1] - ev[k]) if (ev is not None and len(ev) > k) else 0.0
    weak = bool(off.std() < 1e-3 or gap < 0.01 or ncomp > 1)
    T = _WEAK if weak else _NORMAL
    Dsil = np.sqrt(np.clip(1.0 - np.clip(S, 0.0, 1.0), 0.0, None))
    Dsil = (Dsil + Dsil.T) / 2.0
    np.fill_diagonal(Dsil, 0.0)
    met = _metrics(S, W, Dsil, lab)
    nsig = _signals(met, T)
    if ref is None:
        return bool((not weak) and nsig >= 3)           # no reference: three structural signals on a non-weak graph
    if _literal_shortcut(S, k, lab):
        return False
    rmet = _metrics(S, W, Dsil, ref)
    rmet2 = _metrics(S, W, Dsil, ref2)
    ari, nmi = _ari_nmi(lab, ref)
    agree_any = ari >= T['agree'] or nmi >= T['agree']
    agree_full = ari >= T['agree'] and nmi >= T['agree']
    ncut_ok = met['ncut'] <= rmet['ncut'] + T['ncut_slack']
    # floors: against the weaker of the two spectral references (silhouette varies a lot between valid embeddings)
    floors = (met['ncut'] <= max(rmet['ncut'], rmet2['ncut']) + T['ncut_floor']) and \
             (met['sil'] >= min(rmet['sil'], rmet2['sil']) - T['sil_floor'])
    if _close_to_pattern(S, k, lab):
        return bool(agree_full and floors and nsig >= 2)
    return bool((agree_any or ncut_ok) and nsig >= 1 and floors)


def is_solution(problem, solution):
    return _run(_check, problem, solution)
