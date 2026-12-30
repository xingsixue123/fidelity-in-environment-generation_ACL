"""Validator for the spectral_clustering task.

Only solution["labels"] is read (the "n_clusters" output key is optional).
Labels: length-n list/tuple/1-D array of non-negative integers (integral
floats are cast to int; other floats, bools and negatives are rejected).
Distinct label count: exactly k when n > k (any non-negative values, not
necessarily 0..k-1); exactly one when k == 1; exactly n when n <= k (the last
two cases are then accepted, there is only one such partition).

Otherwise (n > k >= 2) the answer is graded against a deterministic spectral
reference built here (no sklearn labels): W = similarity clipped to [0, 1],
symmetrised, zero diagonal; top-k eigenvectors of D^-1/2 W D^-1/2 (= the k
smallest of the normalized Laplacian); rows normalised to unit length;
k-means with farthest-first initialisation (first centre = row farthest from
the mean, ties to the lowest index) and 15 Lloyd iterations.

Weak-signal graph: off-diagonal std < 1e-3, or Laplacian eigengap
lambda_{k+1} - lambda_k < 0.01, or W disconnected.  Thresholds (normal / weak):
  quality   ARI >= 0.65 or NMI >= 0.65 vs the reference (0.50 weak),
            or Ncut <= Ncut_ref + 0.10 (0.20 weak);
  signals   at least one of: mean within-cluster minus mean between-cluster
            similarity >= 0.05 (0.02), same-cluster rate of the top-10% most
            similar pairs >= 0.60 (0.50), silhouette on sqrt(1 - S) >= 0.06
            (-0.02), weighted modularity >= 0.04 (-0.02);
  floors    Ncut <= Ncut_ref + 0.18 (0.35) and silhouette >= silhouette_ref
            - 0.10 (0.20).
Shortcuts: labels inducing the same partition as argmax over the first k
columns of S, or over any contiguous k-column window, are rejected outright.
Labels close (ARI >= 0.90) to other cheap patterns (equal contiguous blocks,
round robin, degree-rank blocks, argmax over k evenly spaced columns, or the
first / last k-column argmax) additionally need full reference agreement
(max(ARI, NMI) >= 0.95), the floors and at least two structural signals.
If the reference cannot be computed, accept only on a non-weak graph with at
least three structural signals.
"""
import numpy as np
import scipy.linalg
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score

# ---------------------------------------------------------------------------
# Shared defensive helpers (copied verbatim into every validator so that each
# file stays self-contained).
#
# Accepted containers: builtin list / tuple (exact types), plain numpy.ndarray
# (exact type, not subclasses), dict (read through dict.get so that overridden
# __getitem__ in subclasses is never executed).  Accepted scalars: builtin
# int / float / complex / str / None and numpy's own scalar types.  bool and
# numpy.bool_ are never accepted as numbers.  Anything else (generators, lazy
# wrappers, ndarray subclasses, custom number classes, ...) is rejected, so a
# solver cannot defer work into the untimed validator.
# ---------------------------------------------------------------------------
import math as _math
import numpy as _np

_MISSING = object()
_NONE_T = type(None)
_DTYPE_CAT = {"i": "i", "u": "i", "f": "f", "c": "c", "U": "s"}


def _cat(t):
    """Category of a scalar type: i(nt) f(loat) c(omplex) s(tr) n(one) or None."""
    if t is float:
        return "f"
    if t is int:
        return "i"
    if t is complex:
        return "c"
    if t is str:
        return "s"
    if t is _NONE_T:
        return "n"
    try:
        if issubclass(t, _np.generic) and t.__module__ == "numpy":
            if issubclass(t, _np.bool_):
                return None
            if issubclass(t, _np.integer):
                return "i"
            if issubclass(t, _np.floating):
                return "f"
            if issubclass(t, _np.complexfloating):
                return "c"
    except Exception:
        return None
    return None


def _tree_ok(x, depth, kinds, found):
    """True if x is a depth-`depth` nested structure of allowed scalars."""
    t = type(x)
    if t is _np.ndarray:
        if x.ndim != depth:
            return False
        if x.dtype.kind == "O":
            return _tree_ok(x.tolist(), depth, kinds, found)
        c = _DTYPE_CAT.get(x.dtype.kind)
        if c is None or c not in kinds:
            return False
        if x.size:
            found.add(c)
        return True
    if depth == 0:
        c = _cat(t)
        if c is None or c not in kinds:
            return False
        found.add(c)
        return True
    if t is not list and t is not tuple:
        return False
    if depth == 1:
        for tt in set(map(type, x)):
            if tt is _np.ndarray:
                for e in x:
                    if type(e) is _np.ndarray and not _tree_ok(e, 0, kinds, found):
                        return False
                continue
            c = _cat(tt)
            if c is None or c not in kinds:
                return False
            found.add(c)
        return True
    for e in x:
        if not _tree_ok(e, depth - 1, kinds, found):
            return False
    return True


def _real_array(x, depth, shape=None, finite=True, allow_none=False):
    """Convert a nested list/tuple/ndarray of real numbers to float64.

    Returns None when the structure, types or shape are wrong.  With
    allow_none=True, None entries are returned as NaN (callers must separate
    them from genuine NaN themselves)."""
    try:
        kinds = "if" + ("n" if allow_none else "")
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        a = _np.array(x, dtype=_np.float64)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        if finite and not _np.all(_np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _int_array(x, depth, shape=None, allow_integral_float=False):
    """Convert a nested structure of integers to int64 (None on failure).

    Integral floats (3.0) are accepted only if allow_integral_float."""
    try:
        kinds = "if" if allow_integral_float else "i"
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        if "f" in found:
            a = _np.array(x, dtype=_np.float64)
            if not _np.all(_np.isfinite(a)) or not _np.all(a == _np.round(a)):
                return None
            if a.size and (a.max() > 2.0 ** 62 or a.min() < -(2.0 ** 62)):
                return None
            a = a.astype(_np.int64)
        else:
            a = _np.array(x)
            if a.size == 0:
                a = a.astype(_np.int64)
            if a.dtype.kind not in "iu":
                return None
            if a.dtype.kind == "u" and a.size and a.max() > _np.iinfo(_np.int64).max:
                return None
            a = a.astype(_np.int64)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        return a
    except Exception:
        return None


def _complex_array(x, depth, shape=None, allow_str=False):
    """Convert a nested structure of real/complex numbers (and, if allowed,
    numpy-parsable strings such as '1+2j') to complex128, finite only."""
    try:
        kinds = "ifc" + ("s" if allow_str else "")
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        a = _np.array(x, dtype=_np.complex128)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        if not _np.all(_np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _get(d, key):
    """dict lookup that never runs code of dict subclasses; _MISSING if absent."""
    if not isinstance(d, dict):
        return _MISSING
    try:
        return dict.get(d, key, _MISSING)
    except Exception:
        return _MISSING


def _real_scalar(x):
    """A real finite number (int/float, numpy or builtin, not bool) or None."""
    c = _cat(type(x))
    if c not in ("i", "f"):
        if type(x) is _np.ndarray and x.ndim == 0 and _DTYPE_CAT.get(x.dtype.kind) in ("i", "f"):
            x = x.item()
        else:
            return None
    try:
        v = float(x)
    except Exception:
        return None
    if not _math.isfinite(v):
        return None
    return v
# ---------------------------------------------------------------------------


import hashlib as _hashlib
from collections import OrderedDict as _OrderedDict


def _problem_key(*parts):
    """Content hash of the arrays defining a problem (for result caching)."""
    h = _hashlib.sha256()
    for p in parts:
        a = _np.ascontiguousarray(p)
        h.update(str(a.dtype).encode())
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


class _LRU:
    """Tiny LRU cache for deterministic, expensive reference results."""

    def __init__(self, size):
        self.size = size
        self.d = _OrderedDict()

    def get(self, key):
        if key in self.d:
            self.d.move_to_end(key)
            return self.d[key]
        return None

    def put(self, key, value):
        self.d[key] = value
        self.d.move_to_end(key)
        while len(self.d) > self.size:
            self.d.popitem(last=False)
# ---------------------------------------------------------------------------


_CACHE = _LRU(4)

_NORMAL = dict(agree=0.65, ncut_slack=0.10, margin=0.05, pair=0.60, sil=0.06, mod=0.04,
               floor_ncut=0.18, floor_sil=0.10)
_WEAK = dict(agree=0.50, ncut_slack=0.20, margin=0.02, pair=0.50, sil=-0.02, mod=-0.02,
             floor_ncut=0.35, floor_sil=0.20)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


# ----------------------------------------------------------------- reference
def _kmeans_ff(U, k, iters=15):
    n = U.shape[0]
    mean = U.mean(axis=0)
    d0 = np.einsum("ij,ij->i", U - mean, U - mean)
    centers_idx = [int(np.argmax(d0))]
    mind = np.einsum("ij,ij->i", U - U[centers_idx[0]], U - U[centers_idx[0]])
    for _ in range(1, k):
        nxt = int(np.argmax(mind))
        centers_idx.append(nxt)
        dn = np.einsum("ij,ij->i", U - U[nxt], U - U[nxt])
        mind = np.minimum(mind, dn)
    C = U[centers_idx].copy()
    labels = np.zeros(n, dtype=np.int64)
    u2 = np.einsum("ij,ij->i", U, U)
    for _ in range(iters):
        dist = u2[:, None] + np.einsum("ij,ij->i", C, C)[None, :] - 2.0 * (U @ C.T)
        labels = np.argmin(dist, axis=1)
        for c in range(k):
            m = labels == c
            if np.any(m):
                C[c] = U[m].mean(axis=0)
    dist = u2[:, None] + np.einsum("ij,ij->i", C, C)[None, :] - 2.0 * (U @ C.T)
    return np.argmin(dist, axis=1)


def _graph(S):
    W = np.clip(S, 0.0, 1.0)
    W = (W + W.T) / 2.0
    np.fill_diagonal(W, 0.0)
    return W


def _ncut_parts(W, deg, labels):
    _, inv = np.unique(labels, return_inverse=True)
    kk = int(inv.max()) + 1
    H = np.zeros((labels.size, kk))
    H[np.arange(labels.size), inv] = 1.0
    WH = W @ H
    within = np.einsum("ic,ic->c", H, WH)  # sum_{i,j in c} W_ij
    vol = H.T @ deg
    sizes = H.sum(axis=0)
    return within, vol, sizes


def _metrics(W, deg, Dsil, pair_idx, labels):
    n = labels.size
    within, vol, sizes = _ncut_parts(W, deg, labels)
    with np.errstate(all="ignore"):
        terms = np.where(vol > 0, (vol - within) / np.where(vol > 0, vol, 1.0), 0.0)
    ncut = float(np.sum(terms))
    total = float(W.sum())
    w_sum = float(within.sum())
    w_cnt = float(np.sum(sizes * (sizes - 1)))
    b_cnt = float(n * (n - 1)) - w_cnt
    if w_cnt > 0 and b_cnt > 0:
        margin = w_sum / w_cnt - (total - w_sum) / b_cnt
    else:
        margin = -np.inf
    if pair_idx is not None and pair_idx[0].size:
        pair = float(np.mean(labels[pair_idx[0]] == labels[pair_idx[1]]))
    else:
        pair = -np.inf
    try:
        sil = float(silhouette_score(Dsil, labels, metric="precomputed"))
    except Exception:
        sil = -np.inf
    if total > 0:
        mod = float(np.sum(within / total - (vol / total) ** 2))
    else:
        mod = -np.inf
    return dict(ncut=ncut, margin=margin, pair=pair, sil=sil, mod=mod)


def _top_pairs(W):
    n = W.shape[0]
    iu, ju = np.triu_indices(n, 1)
    vals = W[iu, ju]
    t = max(1, int(0.1 * vals.size))
    order = np.argsort(-vals, kind="stable")[:t]
    return iu[order].astype(np.int64), ju[order].astype(np.int64)


def _reference(S, k):
    W = _graph(S)
    n = W.shape[0]
    deg = W.sum(axis=1)
    off = S[~np.eye(n, dtype=bool)]
    std = float(np.std(off)) if off.size else 0.0
    ncomp = connected_components(csr_matrix(W > 0), directed=False)[0]
    weak = std < 1e-3 or ncomp > 1
    ref = dict(W=None, deg=deg, weak=weak, labels=None, ok=False)
    try:
        dis = np.where(deg > 0, 1.0 / np.sqrt(np.where(deg > 0, deg, 1.0)), 0.0)
        M = W * dis[:, None] * dis[None, :]
        M = (M + M.T) / 2.0
        vals, vecs = scipy.linalg.eigh(M, subset_by_index=[n - k - 1, n - 1])
        vals = vals[::-1]
        vecs = vecs[:, ::-1]
        if not (np.all(np.isfinite(vals)) and np.all(np.isfinite(vecs))):
            raise ValueError("non-finite eigenpairs")
        gap = float(vals[k - 1] - vals[k])  # lambda_{k+1} - lambda_k of I - M
        if gap < 0.01:
            weak = True
        U = vecs[:, :k]
        nr = np.linalg.norm(U, axis=1)
        U = U / np.where(nr > 0, nr, 1.0)[:, None]
        labels = _kmeans_ff(U, k)
        ref.update(labels=labels, ok=True, weak=weak)
    except Exception:
        ref.update(ok=False)
    ref["pairs"] = _top_pairs(W)
    return ref


# ----------------------------------------------------------------- shortcuts
def _sliding_argmax(M, k):
    """First index of the max of every length-k window of each row of M."""
    r, n = M.shape
    val = M.copy()
    idx = np.broadcast_to(np.arange(n), (r, n)).copy()
    p = 1
    while p * 2 <= k:
        lv, rv = val[:, :-p], val[:, p:]
        li, ri = idx[:, :-p], idx[:, p:]
        take = rv > lv
        val = np.where(take, rv, lv)
        idx = np.where(take, ri, li)
        p *= 2
    nw = n - k + 1
    lv, li = val[:, :nw], idx[:, :nw]
    rv, ri = val[:, k - p:k - p + nw], idx[:, k - p:k - p + nw]
    take = (rv > lv) | ((rv == lv) & (ri < li))
    return np.where(take, ri, li)


def _same_partition(a, b):
    """a, b integer arrays: do they induce the same partition?"""
    _, ia = np.unique(a, return_inverse=True)
    _, ib = np.unique(b, return_inverse=True)
    if ia.max() != ib.max():
        return False
    pairs = np.unique(ia.astype(np.int64) * (ib.max() + 1) + ib)
    return pairs.size == ia.max() + 1


def _matches_window_argmax(S, labels, k):
    n = S.shape[0]
    _, rep, inv = np.unique(labels, return_index=True, return_inverse=True)
    # cheap filter: the representatives of the clusters must land on distinct
    # columns; then a deterministic sample of rows must agree with their reps.
    A_rep = _sliding_argmax(S[rep], k)  # (k_clusters, n_windows)
    srt = np.sort(A_rep, axis=0)
    cand = np.all(srt[1:] != srt[:-1], axis=0) if rep.size > 1 else np.ones(A_rep.shape[1], bool)
    if not np.any(cand):
        return False
    sample = np.unique(np.linspace(0, n - 1, min(n, 64)).astype(np.int64))
    A_s = _sliding_argmax(S[sample], k)
    ok = np.all(A_s == A_rep[inv[sample]], axis=0)
    cand &= ok
    for w in np.nonzero(cand)[0]:
        pat = np.argmax(S[:, w:w + k], axis=1)
        if _same_partition(pat, labels):
            return True
    return False


def _other_patterns(S, k, deg):
    n = S.shape[0]
    pats = []
    pats.append((np.arange(n) * k) // n)               # equal contiguous blocks
    pats.append(np.arange(n) % k)                       # round robin
    rank = np.empty(n, dtype=np.int64)
    rank[np.argsort(-deg, kind="stable")] = np.arange(n)
    pats.append((rank * k) // n)                        # degree-rank blocks
    cols = (np.arange(k) * n) // k
    pats.append(np.argmax(S[:, cols], axis=1))          # evenly spaced columns
    pats.append(np.argmax(S[:, :k], axis=1))            # first k columns
    pats.append(np.argmax(S[:, n - k:], axis=1))        # last k columns
    return pats


# ----------------------------------------------------------------- main check
def _check(problem, solution):
    S = np.array(_get(problem, "similarity_matrix"), dtype=np.float64)
    k = _get(problem, "n_clusters")
    if isinstance(k, bool) or _cat(type(k)) not in ("i", "f"):
        return False
    if k != int(k):
        return False
    k = int(k)
    if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)) or k < 1:
        return False
    n = S.shape[0]
    labels = _int_array(_get(solution, "labels"), 1, (n,), allow_integral_float=True)
    if labels is None:
        return False
    if n and labels.min() < 0:
        return False
    nd = int(np.unique(labels).size)
    if k == 1:
        return nd == 1
    if n <= k:
        return nd == n
    if nd != k:
        return False

    # outright shortcut: literally the argmax over the first k columns
    if np.array_equal(labels, np.argmax(S[:, :k], axis=1)):
        return False

    W = _graph(S)
    Dsil = np.sqrt(np.clip(1.0 - np.clip(S, 0.0, 1.0), 0.0, None))
    Dsil = (Dsil + Dsil.T) / 2.0
    np.fill_diagonal(Dsil, 0.0)
    key = _problem_key(S, k)
    ref = _CACHE.get(key)
    if ref is None:
        ref = _reference(S, k)
        if ref["ok"]:
            ref["m"] = _metrics(W, ref["deg"], Dsil, ref["pairs"], ref["labels"])
        _CACHE.put(key, ref)

    th = _WEAK if ref["weak"] else _NORMAL
    m = _metrics(W, ref["deg"], Dsil, ref["pairs"], labels)
    signals = int(m["margin"] >= th["margin"]) + int(m["pair"] >= th["pair"]) \
        + int(m["sil"] >= th["sil"]) + int(m["mod"] >= th["mod"])

    if not ref["ok"]:
        return (not ref["weak"]) and signals >= 3

    rl = ref["labels"]
    rm = ref["m"]
    ari = float(adjusted_rand_score(rl, labels))
    nmi = float(normalized_mutual_info_score(rl, labels))
    agree = ari >= th["agree"] or nmi >= th["agree"]
    ncut_ok = m["ncut"] <= rm["ncut"] + th["ncut_slack"]
    floors = (m["ncut"] <= rm["ncut"] + th["floor_ncut"]) and (m["sil"] >= rm["sil"] - th["floor_sil"])
    if not ((agree or ncut_ok) and signals >= 1 and floors):
        return False

    suspicious = _matches_window_argmax(S, labels, k)
    if not suspicious:
        for pat in _other_patterns(S, k, ref["deg"]):
            if adjusted_rand_score(pat, labels) >= 0.90:
                suspicious = True
                break
    if suspicious:
        full = max(ari, nmi) >= 0.95 or (
            max(ari, nmi) >= 0.50
            and m["ncut"] <= rm["ncut"] + 0.02 and m["sil"] >= rm["sil"] - 0.02)
        if not full or signals < 2:
            return False
    return True
