"""Validator for the spectral_clustering task.

Only solution['labels'] is read: n non-negative integer labels (integral floats accepted and cast to int; bools
rejected) using exactly k distinct values when n > k (exactly n values when n <= k).

Quality is judged against the validator's own deterministic spectral reference (not sklearn's labels): W = similarity
clipped to [0, 1] with zero diagonal, the k leading eigenvectors of D^-1/2 W D^-1/2 (= the k smallest of the
normalized Laplacian), rows normalized to unit length, k-means with farthest-first initialization and 15 Lloyd
iterations.  With the standard k-way Ncut = sum over clusters of cut(C, V\\C) / vol(C):
  * agreement: ARI >= 0.65 or NMI >= 0.65 versus the reference, or Ncut <= Ncut_ref + 0.10;
  * at least one structural signal: mean within-cluster minus between-cluster similarity >= 0.05, same-cluster rate
    of the top-10% most similar pairs >= 0.60, silhouette on sqrt(1 - S) >= 0.06, or weighted modularity >= 0.04;
  * floors: Ncut <= Ncut_ref + 0.18 and silhouette >= silhouette_ref - 0.10.
Weak-signal graphs (off-diagonal std < 1e-3, eigengap < 0.01, or disconnected) use 0.50 / Ncut slack 0.20 / margin
0.02 / pair rate 0.50 / silhouette and modularity -0.02 / floors 0.35 and 0.20.
Shortcuts: labels identical (as an array) to argmax over the first k columns of the similarity matrix are rejected
outright.  Labels identical to the argmax over any other contiguous k-column window, or close (ARI >= 0.90) to another
shortcut partition (the first-k-columns argmax up to relabeling, contiguous index blocks, round-robin i mod k,
argmax over evenly spaced anchor columns, degree-quantile blocks), pass only with full reference agreement (ARI and NMI both >= the agreement threshold), the
floors and at least two structural signals.  If the reference cannot be computed, only answers with at least three
structural signals on a non-weak graph (judged by off-diagonal std and connectivity) pass.  The labels need not be
0..k-1 and no 'n_clusters' key is required.
"""

# ----------------------------------------------------------------------------------------------------------------
# Shared input-sanitising helpers (the same block is copied into every validator file so each file is standalone).
#
# Solutions are read only through C-level base-class methods (list.__iter__, dict.items, ndarray.view, ...) and
# turned into plain lists / dicts / numeric numpy arrays / Python scalars.  Generators, custom objects, lazy wrappers
# and anything else that could run solver-defined code inside the validator are rejected.
# ----------------------------------------------------------------------------------------------------------------
import math
import warnings

import numpy as np


class _Reject(Exception):
    """Internal: the solution is malformed or wrong; is_solution returns False."""


def _numpy_scalar_types():
    out = set()
    for t in set(np.sctypeDict.values()):
        try:
            if issubclass(t, (np.bool_, np.integer, np.floating, np.complexfloating)):
                out.add(t)
        except TypeError:
            pass
    return frozenset(out)


_NP_SCALARS = _numpy_scalar_types()
_PY_SCALARS = frozenset((bool, int, float, complex))
_NONE_T = type(None)
_MAX_DEPTH = 8


def _np_scalar(x):
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return float(x)
    return complex(x)


def _clean(x, allow_str=False, allow_none=False, depth=0):
    """Plain, fully materialised copy of x (see module comment); raises _Reject on anything unexpected."""
    if depth > _MAX_DEPTH:
        raise _Reject("nesting too deep")
    t = type(x)
    if t in _PY_SCALARS:
        return x
    if t in _NP_SCALARS:
        return _np_scalar(x)
    if t is _NONE_T:
        if allow_none:
            return None
        raise _Reject("None")
    if t is str:
        if allow_str:
            return x
        raise _Reject("str")
    if issubclass(t, np.ndarray):
        a = np.ndarray.view(x, np.ndarray)
        kind = a.dtype.kind
        if kind in "biufc":
            return np.array(a, copy=True)
        if kind == "O" or (kind == "U" and allow_str):
            return _clean(np.ndarray.tolist(a), allow_str, allow_none, depth + 1)
        raise _Reject("unsupported array dtype")
    if issubclass(t, list) or issubclass(t, tuple):
        items = list(list.__iter__(x)) if issubclass(t, list) else list(tuple.__iter__(x))
        ok = _PY_SCALARS
        if allow_none:
            ok = ok | {_NONE_T}
        if allow_str:
            ok = ok | {str}
        if set(map(type, items)) <= ok:
            return items
        return [_clean(v, allow_str, allow_none, depth + 1) for v in items]
    if issubclass(t, dict):
        out = {}
        for k, v in dict.items(x):
            if type(k) is not str:
                raise _Reject("non-str key")
            out[k] = _clean(v, allow_str, allow_none, depth + 1)
        return out
    raise _Reject("unsupported type %r" % (t,))


def _get(d, key):
    """d[key] for a cleaned dict; missing key / non-dict raises _Reject."""
    if type(d) is not dict or key not in d:
        raise _Reject("missing key %r" % (key,))
    return d[key]


def _has_bool(x):
    t = type(x)
    if t is bool:
        return True
    if t is list:
        types = set(map(type, x))
        if bool in types:
            return True
        return any(_has_bool(v) for v in x if type(v) is list or type(v) is np.ndarray)
    if t is np.ndarray:
        return x.dtype.kind == "b"
    return False


def _real_array(x, shape=None, finite=True, imag_tol=1e-9):
    """Cleaned structure -> float64 ndarray (bools allowed as 0/1, complex only with negligible imaginary part)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a = np.array(x)
    kind = a.dtype.kind
    if kind == "c":
        re, im = a.real, a.imag
        scale = max(1.0, float(np.max(np.abs(re)))) if re.size and np.all(np.isfinite(re)) else 1.0
        if im.size and not np.all(np.abs(im) <= imag_tol * scale):
            raise _Reject("complex values")
        a = re
        kind = a.dtype.kind
    if kind not in "biuf":
        raise _Reject("non-numeric values")
    a = a.astype(np.float64)
    if shape is not None and a.shape != tuple(shape):
        raise _Reject("shape %r != %r" % (a.shape, tuple(shape)))
    if finite and not np.all(np.isfinite(a)):
        raise _Reject("non-finite values")
    return a


def _int_array(x, shape=None, allow_float=False):
    """Cleaned structure -> int64 ndarray. Bools are rejected; integral floats only if allow_float."""
    if _has_bool(x):
        raise _Reject("bool used as integer")
    a = np.array(x)
    kind = a.dtype.kind
    if a.size == 0 and kind == "f":
        a = a.astype(np.int64)
        kind = "i"
    if kind == "f":
        if not allow_float:
            raise _Reject("float used as integer")
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or (a.size and np.max(np.abs(a)) > 2.0 ** 62):
            raise _Reject("non-integral value")
        a = a.astype(np.int64)
    elif kind == "u":
        if a.size and np.max(a) > 2 ** 62:
            raise _Reject("integer too large")
        a = a.astype(np.int64)
    elif kind == "i":
        a = a.astype(np.int64)
    else:
        raise _Reject("non-integer values")
    if shape is not None and a.shape != tuple(shape):
        raise _Reject("shape %r != %r" % (a.shape, tuple(shape)))
    return a
# ---------------------------------------------- end of shared helpers ----------------------------------------------

import scipy.linalg as _sla
from scipy.sparse import csr_matrix as _csr_matrix
from scipy.sparse.csgraph import connected_components as _connected_components
from sklearn.metrics import adjusted_rand_score as _ari
from sklearn.metrics import normalized_mutual_info_score as _nmi
from sklearn.metrics import silhouette_score as _silhouette

_NORMAL = dict(agree=0.65, ncut_slack=0.10, margin=0.05, pair=0.60, sil=0.06, mod=0.04, floor_ncut=0.18, floor_sil=0.10)
_WEAK = dict(agree=0.50, ncut_slack=0.20, margin=0.02, pair=0.50, sil=-0.02, mod=-0.02, floor_ncut=0.35, floor_sil=0.20)
_CLOSE_ARI = 0.90
_LLOYD_ITERS = 15


# ------------------------------------------------------------------ reference ------------------------------------
def _embedding(W, k):
    """Top-k eigenvectors of D^-1/2 W D^-1/2 (rows normalized) and its k+1 leading eigenvalues (descending)."""
    n = W.shape[0]
    deg = W.sum(axis=1)
    dinv = np.zeros(n)
    pos = deg > 0
    dinv[pos] = 1.0 / np.sqrt(deg[pos])
    M = dinv[:, None] * W * dinv[None, :]
    M = (M + M.T) / 2.0
    m = min(n, k + 1)
    vals, vecs = _sla.eigh(M, subset_by_index=[n - m, n - 1])
    order = np.argsort(-vals, kind="stable")
    vals = vals[order]
    vecs = vecs[:, order]
    U = vecs[:, :k]
    norms = np.linalg.norm(U, axis=1)
    U = np.where(norms[:, None] > 1e-12, U / np.maximum(norms, 1e-300)[:, None], 0.0)
    return U, vals


def _sqdist(X, C):
    d = (X * X).sum(axis=1)[:, None] + (C * C).sum(axis=1)[None, :] - 2.0 * (X @ C.T)
    return np.maximum(d, 0.0)


def _farthest_first_kmeans(U, k):
    n = U.shape[0]
    first = int(np.argmax(((U - U.mean(axis=0)) ** 2).sum(axis=1)))
    centers = [first]
    mind = ((U - U[first]) ** 2).sum(axis=1)
    for _ in range(1, k):
        nxt = int(np.argmax(mind))
        centers.append(nxt)
        mind = np.minimum(mind, ((U - U[nxt]) ** 2).sum(axis=1))
    C = U[centers].copy()
    labels = np.argmin(_sqdist(U, C), axis=1)
    for _ in range(_LLOYD_ITERS):
        for c in range(k):
            members = labels == c
            if np.any(members):
                C[c] = U[members].mean(axis=0)
        labels = np.argmin(_sqdist(U, C), axis=1)
    return labels


# ------------------------------------------------------------------ metrics --------------------------------------
def _onehot(labels):
    _, inv = np.unique(labels, return_inverse=True)
    H = np.zeros((labels.size, inv.max() + 1 if labels.size else 0))
    H[np.arange(labels.size), inv] = 1.0
    return H


def _ncut(W, deg, H):
    """Standard k-way normalized cut (Shi & Malik): sum over clusters of cut(C, V \\ C) / vol(C)."""
    vol = H.T @ deg
    within = np.einsum("ic,ic->c", H, W @ H)
    cut = vol - within
    terms = np.where(vol > 0, cut / np.where(vol > 0, vol, 1.0), 0.0)
    return float(np.sum(terms))


def _modularity(W, deg, H):
    two_m = float(deg.sum())
    if two_m <= 0:
        return 0.0
    within = np.einsum("ic,ic->c", H, W @ H)
    vol = H.T @ deg
    return float(np.sum(within / two_m - (vol / two_m) ** 2))


def _margin(W, H):
    n = W.shape[0]
    sizes = H.sum(axis=0)
    within_sum = float(np.einsum("ic,ic->", H, W @ H))  # diagonal of W is zero
    within_pairs = float(np.sum(sizes * (sizes - 1)))
    total_sum = float(W.sum())
    total_pairs = float(n * (n - 1))
    between_pairs = total_pairs - within_pairs
    if within_pairs <= 0 or between_pairs <= 0:
        return 0.0
    return within_sum / within_pairs - (total_sum - within_sum) / between_pairs


def _pair_rate(top_i, top_j, labels):
    if top_i.size == 0:
        return 0.0
    return float(np.mean(labels[top_i] == labels[top_j]))


def _sil(Dist, labels):
    n = labels.size
    nl = np.unique(labels).size
    if nl < 2 or nl > n - 1:
        return 0.0
    return float(_silhouette(Dist, labels, metric="precomputed"))


# ------------------------------------------------------------------ shortcuts ------------------------------------
def _argmax_first_k_exact(S, labels, k):
    """True if labels equal argmax(S[:, :k], axis=1) exactly (the classic shortcut)."""
    return bool(np.array_equal(np.argmax(S[:, :k], axis=1), labels))


def _argmax_window_exact(S, labels, k):
    """True if labels equal argmax(S[:, j:j+k], axis=1) for some window start j (exact array equality)."""
    n = S.shape[0]
    if k < 1 or k > n or labels.max() >= k:
        return False
    nw = n - k + 1
    rows = np.unique(np.linspace(0, n - 1, min(n, 32)).astype(np.int64))
    cand = np.arange(nw)
    win = np.lib.stride_tricks.sliding_window_view(S[rows], k, axis=1)  # (r, nw, k)
    am = np.argmax(win, axis=2)  # (r, nw)
    ok = np.all(am == labels[rows][:, None], axis=0)
    cand = cand[ok]
    for j in cand.tolist():
        if np.array_equal(np.argmax(S[:, j:j + k], axis=1), labels):
            return True
    return False


def _shortcut_partitions(S, deg, k):
    """Cheap index/degree based labelings a speed-optimised solver could emit instead of clustering."""
    n = S.shape[0]
    idx = np.arange(n)
    pats = [np.argmax(S[:, :k], axis=1)]  # first-k-columns argmax up to relabeling
    pats += [(idx * k) // n, idx % k]  # contiguous index blocks, round robin
    anchors = np.unique(np.floor((np.arange(k) + 0.5) * n / k).astype(np.int64))
    pats.append(np.argmax(S[:, anchors], axis=1))  # argmax over evenly spaced anchor columns
    order = np.argsort(deg, kind="stable")
    q = np.empty(n, dtype=np.int64)
    q[order] = (idx * k) // n
    pats.append(q)  # degree quantiles
    return pats


# ------------------------------------------------------------------ main check -----------------------------------
def _check(problem, solution):
    S = np.array(problem["similarity_matrix"], dtype=np.float64)
    k = int(problem["n_clusters"])
    if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)) or k < 1:
        return False
    n = S.shape[0]
    labels = _int_array(_get(_clean(solution), "labels"), shape=(n,), allow_float=True)
    if n == 0:
        return True
    if labels.min() < 0:
        return False
    n_used = np.unique(labels).size
    if n <= k:
        return n_used == n
    if n_used != k:
        return False
    if k == 1:
        return True

    if _argmax_first_k_exact(S, labels, k):
        return False
    window_match = _argmax_window_exact(S, labels, k)

    W = np.clip(S, 0.0, 1.0)
    np.fill_diagonal(W, 0.0)
    W = (W + W.T) / 2.0
    deg = W.sum(axis=1)
    Dist = np.sqrt(np.clip(1.0 - np.clip(S, 0.0, 1.0), 0.0, None))
    Dist = (Dist + Dist.T) / 2.0
    np.fill_diagonal(Dist, 0.0)

    iu, ju = np.triu_indices(n, 1)
    off = W[iu, ju]
    ntop = max(1, int(math.ceil(0.10 * off.size)))
    top = np.argpartition(-off, ntop - 1)[:ntop]
    top_i, top_j = iu[top], ju[top]
    off_std = float(np.std(off))
    n_comp = _connected_components(_csr_matrix(W > 0), directed=False)[0]

    try:
        U, mu = _embedding(W, k)
        ref = _farthest_first_kmeans(U, k)
        eigengap = float(mu[k - 1] - mu[k]) if mu.size > k else 0.0
        ref_ok = np.all(np.isfinite(U)) and np.unique(ref).size >= 2
    except Exception:
        ref_ok = False
        eigengap = math.inf  # unknown: weakness then judged by off-diagonal std and connectivity only
    weak = off_std < 1e-3 or eigengap < 0.01 or n_comp > 1
    th = _WEAK if weak else _NORMAL

    H = _onehot(labels)
    ncut = _ncut(W, deg, H)
    sil = _sil(Dist, labels)
    signals = [
        _margin(W, H) >= th["margin"],
        _pair_rate(top_i, top_j, labels) >= th["pair"],
        sil >= th["sil"],
        _modularity(W, deg, H) >= th["mod"],
    ]
    n_signals = int(sum(signals))

    if not ref_ok:
        return (not weak) and n_signals >= 3

    Hr = _onehot(ref)
    ncut_ref = _ncut(W, deg, Hr)
    sil_ref = _sil(Dist, ref)
    ari = float(_ari(ref, labels))
    nmi = float(_nmi(ref, labels))
    floor = ncut <= ncut_ref + th["floor_ncut"] and sil >= sil_ref - th["floor_sil"]
    if not floor:
        return False

    close = window_match or any(_ari(p, labels) >= _CLOSE_ARI for p in _shortcut_partitions(S, deg, k))
    if close:
        return ari >= th["agree"] and nmi >= th["agree"] and n_signals >= 2
    agree = ari >= th["agree"] or nmi >= th["agree"] or ncut <= ncut_ref + th["ncut_slack"]
    return bool(agree and n_signals >= 1)


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(_check(problem, solution))
    except Exception:
        return False
