"""Validator for the spectral_clustering task.

Only solution["labels"] is read (an "n_clusters" key is optional and ignored). labels: n non-negative integers
(integral floats are cast to int; bools reject), any values. They must use exactly k distinct values when n > k
(exactly one for k = 1, exactly n for n <= k; those degenerate cases need nothing else).

Graph: S = similarity clipped to [0, 1] (symmetrised), W = S with zero diagonal, degrees d = W 1.
Own deterministic reference (true labels are not available): top-k eigenvectors of the normalized affinity
D^-1/2 W D^-1/2 (= the k smallest of the normalized Laplacian), rows normalised to unit length, farthest-first
initialisation (first centre = row farthest from the mean, lowest index on ties), 15 Lloyd iterations.
Quality measures of a labelling: Ncut = sum_c cut(c)/vol(c); silhouette on distances sqrt(1 - S); weighted
modularity; mean within- minus mean between-cluster similarity; same-cluster rate among the top 10% most similar
pairs (stable order).
Weak-signal graph: off-diagonal std < 1e-3, eigengap (k-th minus (k+1)-th largest affinity eigenvalue) < 0.01,
or disconnected. Thresholds normal / weak:
  agreement  ARI >= 0.65 / 0.50 or NMI >= 0.65 / 0.50 vs the reference, or Ncut <= ref Ncut + 0.10 / 0.20
  signals    margin >= 0.05 / 0.02, pair rate >= 0.60 / 0.50, silhouette >= 0.06 / -0.02,
             modularity >= 0.04 / -0.02 (at least one must hold)
  floors     Ncut <= ref Ncut + 0.18 / 0.35 and silhouette >= ref silhouette - 0.10 / 0.20
Shortcuts: labels literally equal (same values) to argmax over the first k columns of the similarity matrix
(as given, or with zero diagonal) are rejected outright. Labels literally equal to argmax over any other
contiguous k-column window, or close (ARI >= 0.98) to other cheap patterns (contiguous equal blocks, round robin,
degree-quantile bins, first-k-columns argmax as a partition) pass only with full reference agreement (ARI and
NMI thresholds and the Ncut slack all met - or quality at least that of the reference: Ncut <= ref + 0.01 and
silhouette >= ref - 0.01), the floors and at least two structural signals. (Window matches
are not rejected outright: on well-separated data a correct clustering - including the task's own reference
output - is often the same partition as some window argmax.)
Without a reference (eigendecomposition failure) the answer passes only on a non-weak graph with at least three
structural signals (normal thresholds).
"""
import scipy.linalg as _sla
from scipy.sparse.csgraph import connected_components as _connected_components
from sklearn.metrics import adjusted_rand_score as _ari
from sklearn.metrics import normalized_mutual_info_score as _nmi
from sklearn.metrics import silhouette_score as _silhouette_score

# ----------------------------------------------------------------------------------------------
# Shared input helpers (copied into every validator so each file is self-contained).
# Solutions are only accepted as builtin containers / scalars or plain numpy arrays: no ndarray
# subclasses, generators, lazy wrappers or custom objects, so no work can be deferred into the
# validator and no user code runs while the answer is inspected.
# ----------------------------------------------------------------------------------------------
import collections as _collections
import contextlib as _contextlib
import math as _math
import warnings as _warnings

import numpy as np

_INT_TYPES = frozenset([int, np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32,
                        np.uint64, np.longlong, np.ulonglong, np.intc, np.uintc])
_FLOAT_TYPES = frozenset([float, np.float16, np.float32, np.float64, np.longdouble])
_BOOL_TYPES = frozenset([bool, np.bool_])
_COMPLEX_TYPES = frozenset([complex, np.complex64, np.complex128, np.clongdouble])
_REAL_TYPES = _INT_TYPES | _FLOAT_TYPES
_DICT_TYPES = (dict, _collections.OrderedDict, _collections.defaultdict)
_SEQ_TYPES = (list, tuple)


def _is_dict(x):
    return type(x) in _DICT_TYPES


def _is_seq(x):
    """Builtin list/tuple or a plain (non-subclass) numpy array."""
    return type(x) in _SEQ_TYPES or type(x) is np.ndarray


def _kinds_for(allowed):
    kinds = set()
    if allowed & _INT_TYPES:
        kinds.update('iu')
    if allowed & _FLOAT_TYPES:
        kinds.add('f')
    if allowed & _BOOL_TYPES:
        kinds.add('b')
    if allowed & _COMPLEX_TYPES:
        kinds.add('c')
    if str in allowed:
        kinds.add('U')
    return kinds


def _walk_ok(x, depth, allowed, kinds):
    """True iff x is a depth-`depth` nest of list/tuple/plain ndarray whose leaves have allowed types."""
    t = type(x)
    if t is np.ndarray:
        if x.ndim != depth:
            return False
        k = x.dtype.kind
        if k == 'O':
            return set(map(type, x.ravel().tolist())) <= allowed
        return k in kinds
    if t is not list and t is not tuple:
        return False
    if depth == 1:
        return set(map(type, x)) <= allowed
    for e in x:
        if not _walk_ok(e, depth - 1, allowed, kinds):
            return False
    return True


def _as_array(x, ndim, allowed, dtype=np.float64, shape=None):
    """Convert x to a fresh ndarray of `dtype` with `ndim` dims (and `shape` if given); None if invalid."""
    try:
        if ndim == 0:
            if type(x) not in allowed:
                return None
            arr = np.array(x, dtype=dtype)
        else:
            if not _walk_ok(x, ndim, allowed, _kinds_for(allowed)):
                return None
            if type(x) is np.ndarray and x.dtype.kind == 'O':
                arr = np.array(x.tolist(), dtype=dtype)
            elif type(x) is np.ndarray and x.dtype.kind == 'c' and np.dtype(dtype).kind != 'c':
                return None
            else:
                arr = np.array(x, dtype=dtype)
        if arr.ndim != ndim:
            return None
        if shape is not None and tuple(arr.shape) != tuple(shape):
            return None
        return arr
    except Exception:
        return None


def _as_real(x, ndim, shape=None, allow_bool=False, finite=True):
    allowed = _REAL_TYPES | _BOOL_TYPES if allow_bool else _REAL_TYPES
    arr = _as_array(x, ndim, allowed, np.float64, shape)
    if arr is None:
        return None
    if finite and not np.all(np.isfinite(arr)):
        return None
    return arr


def _as_int(x, ndim, shape=None, allow_integral_float=False):
    """Integer array; with allow_integral_float, finite integral floats are accepted (cast to int)."""
    if not allow_integral_float:
        arr = _as_array(x, ndim, _INT_TYPES, np.int64, shape)
        return arr
    arr = _as_array(x, ndim, _REAL_TYPES, np.float64, shape)
    if arr is None or not np.all(np.isfinite(arr)) or np.any(arr != np.round(arr)):
        return None
    if arr.size and np.max(np.abs(arr)) > 2.0 ** 62:
        return None
    return arr.astype(np.int64)


def _as_scalar(x, allow_bool=False):
    """A finite real number as a Python float, or None."""
    allowed = _REAL_TYPES | _BOOL_TYPES if allow_bool else _REAL_TYPES
    if type(x) is np.ndarray and x.ndim == 0 and x.dtype.kind in _kinds_for(allowed):
        x = x[()]
    if type(x) not in allowed:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if _math.isfinite(v) else None


_MISSING = object()


def _get(d, key):
    """dict lookup that never triggers __missing__ / default factories; _MISSING if absent."""
    return dict.get(d, key, _MISSING)


try:  # threadpoolctl ships with scikit-learn; used only to cap BLAS threads (see _blas_limits)
    from threadpoolctl import threadpool_limits as _tp_limits
except Exception:  # pragma: no cover
    _tp_limits = None

_BLAS_THREADS = 4


def _blas_limits():
    """Cap BLAS/OpenMP threads: two OpenBLAS copies (numpy's and scipy's) with many spinning threads can slow
    LAPACK calls down by orders of magnitude; results do not depend on this."""
    if _tp_limits is None:
        return _contextlib.nullcontext()
    try:
        return _tp_limits(limits=_BLAS_THREADS)
    except Exception:
        return _contextlib.nullcontext()


def _run_guarded(check, problem, solution):
    """Run check(problem, solution) with warnings silenced; never raise, always return a bool."""
    try:
        with _warnings.catch_warnings():
            _warnings.simplefilter('ignore')
            with np.errstate(all='ignore'), _blas_limits():
                r = check(problem, solution)
        return bool(r) if type(r) in (bool, np.bool_) else False
    except Exception:
        return False
# ----------------------------------------------------------------------------------------------

_NORMAL = dict(agree=0.65, ncut_slack=0.10, margin=0.05, pair=0.60, sil=0.06, mod=0.04,
               floor_ncut=0.18, floor_sil=0.10)
_WEAK = dict(agree=0.50, ncut_slack=0.20, margin=0.02, pair=0.50, sil=-0.02, mod=-0.02,
             floor_ncut=0.35, floor_sil=0.20)
_CLOSE_ARI = 0.98
_LLOYD_ITERS = 15
_WINDOW_BLOCK_ELEMS = 20_000_000


def _same_partition(a, b):
    """a, b: non-negative int label vectors. True iff they induce the same partition."""
    a = np.asarray(a, dtype=np.int64)
    b = np.asarray(b, dtype=np.int64)
    kb = int(b.max()) + 1
    return np.unique(a).size == np.unique(b).size == np.unique(a * kb + b).size


def _canon(labels):
    return np.unique(labels, return_inverse=True)[1].astype(np.int64)


def _window_shortcut_match(S0, labels, k):
    """True iff `labels` literally equals argmax over some contiguous k-column window of S0 (same values)."""
    n = S0.shape[0]
    nwin = n - k + 1
    if nwin <= 0 or np.any(labels >= k):
        return False
    view = np.lib.stride_tricks.sliding_window_view(S0, k, axis=1)        # n x nwin x k (no copy)
    step = max(1, _WINDOW_BLOCK_ELEMS // max(1, n * k))
    for a in range(0, nwin, step):
        A = np.argmax(view[:, a:a + step, :], axis=2)                         # n x b
        if np.any(np.all(A == labels[:, None], axis=0)):
            return True
    return False


def _embedding_and_gap(W, k):
    n = W.shape[0]
    deg = W.sum(axis=1)
    dis = np.zeros(n)
    pos = deg > 0
    dis[pos] = 1.0 / np.sqrt(deg[pos])
    M = W * dis[:, None] * dis[None, :]
    M = 0.5 * (M + M.T)
    vals, vecs = _sla.eigh(M, subset_by_index=[n - k - 1, n - 1])           # ascending, k+1 of them
    gap = float(vals[-k] - vals[-k - 1])
    U = vecs[:, ::-1][:, :k]
    norms = np.linalg.norm(U, axis=1)
    nz = norms > 0
    U[nz] /= norms[nz, None]
    return U, gap


def _reference_labels(U, k):
    n = U.shape[0]
    first = int(np.argmax(np.sum((U - U.mean(axis=0)) ** 2, axis=1)))
    centers = [first]
    mind = np.sum((U - U[first]) ** 2, axis=1)
    for _ in range(1, k):
        nxt = int(np.argmax(mind))
        centers.append(nxt)
        mind = np.minimum(mind, np.sum((U - U[nxt]) ** 2, axis=1))
    C = U[centers].copy()
    labels = np.zeros(n, dtype=np.int64)
    for _ in range(_LLOYD_ITERS):
        d2 = np.sum(U ** 2, axis=1)[:, None] + np.sum(C ** 2, axis=1)[None, :] - 2.0 * U @ C.T
        labels = np.argmin(d2, axis=1)
        for c in range(k):
            m = labels == c
            if np.any(m):
                C[c] = U[m].mean(axis=0)
    return labels


class _Graph:
    def __init__(self, S):
        n = S.shape[0]
        self.n = n
        self.S = S
        W = S.copy()
        np.fill_diagonal(W, 0.0)
        self.W = W
        self.deg = W.sum(axis=1)
        self.two_m = float(self.deg.sum())
        self.total = float(W.sum())
        iu = np.triu_indices(n, 1)
        self.iu = iu
        vals = S[iu]
        self.offdiag_std = float(np.std(vals)) if vals.size else 0.0
        m = max(1, int(np.ceil(0.1 * vals.size)))
        order = np.argsort(-vals, kind='stable')[:m]
        self.top_i, self.top_j = iu[0][order], iu[1][order]
        D = np.sqrt(np.clip(1.0 - S, 0.0, 1.0))
        np.fill_diagonal(D, 0.0)
        self.D = D

    def measures(self, L, k):
        n = self.n
        Z = np.zeros((n, k))
        Z[np.arange(n), L] = 1.0
        assoc = np.einsum('ic,ic->c', Z, self.W @ Z)
        vol = Z.T @ self.deg
        sizes = Z.sum(axis=0)
        cut = vol - assoc
        ncut = float(np.sum(np.where(vol > 0, cut / np.where(vol > 0, vol, 1.0), 0.0)))
        within_pairs = float(np.sum(sizes * (sizes - 1.0)))
        between_pairs = float(n * (n - 1)) - within_pairs
        within_sum = float(assoc.sum())
        between_sum = self.total - within_sum
        w_mean = within_sum / within_pairs if within_pairs > 0 else 0.0
        b_mean = between_sum / between_pairs if between_pairs > 0 else 0.0
        margin = w_mean - b_mean
        pair_rate = float(np.mean(L[self.top_i] == L[self.top_j])) if self.top_i.size else 0.0
        if self.two_m > 0:
            modularity = float(np.sum(assoc / self.two_m - (vol / self.two_m) ** 2))
        else:
            modularity = 0.0
        try:
            sil = float(_silhouette_score(self.D, L, metric='precomputed')) if 2 <= np.unique(L).size <= n - 1 \
                else -1.0
        except Exception:
            sil = -1.0
        return dict(ncut=ncut, margin=margin, pair=pair_rate, mod=modularity, sil=sil)


def _signals(meas, th):
    return int(meas['margin'] >= th['margin']) + int(meas['pair'] >= th['pair']) + \
        int(meas['sil'] >= th['sil']) + int(meas['mod'] >= th['mod'])


def _check(problem, solution):
    S0 = np.array(problem['similarity_matrix'], dtype=np.float64)
    k = problem['n_clusters']
    if S0.ndim != 2 or S0.shape[0] != S0.shape[1] or not np.all(np.isfinite(S0)):
        return False
    if type(k) not in _INT_TYPES or k < 1:
        return False
    k = int(k)
    n = S0.shape[0]
    if not _is_dict(solution):
        return False
    labels = _as_int(_get(solution, 'labels'), 1, shape=(n,), allow_integral_float=True)
    if labels is None or np.any(labels < 0):
        return False
    if n == 0:
        return True
    distinct = np.unique(labels).size
    if k == 1:
        return distinct == 1
    if n <= k:
        return distinct == n
    if distinct != k:
        return False
    L = _canon(labels)

    # --- shortcuts -------------------------------------------------------------------------------------
    # Rejected outright: labels literally equal to argmax over the first k columns (as given / zero diagonal).
    S0z = S0.copy()
    np.fill_diagonal(S0z, 0.0)
    first_raw = np.argmax(S0[:, :k], axis=1)
    first_zero = np.argmax(S0z[:, :k], axis=1)
    if np.array_equal(labels, first_raw) or np.array_equal(labels, first_zero):
        return False
    # Literally equal to a k-column-window argmax (any window): "close to a shortcut" (strict tier), not an
    # outright rejection, because on well-separated data a good clustering often coincides with such a pattern.
    window_match = _window_shortcut_match(S0, labels, k)

    # --- graph and measures ---------------------------------------------------------------------------
    S = np.clip(0.5 * (S0 + S0.T), 0.0, 1.0)
    np.fill_diagonal(S, 1.0)
    g = _Graph(S)
    n_comp = int(_connected_components(g.W > 0, directed=False)[0])
    try:
        U, gap = _embedding_and_gap(g.W, k)
        ref = _reference_labels(U, k)
        if not np.all(np.isfinite(U)):
            raise ValueError('bad embedding')
    except Exception:
        U, gap, ref = None, None, None
    weak = g.offdiag_std < 1e-3 or n_comp > 1 or (gap is not None and gap < 0.01)
    th = _WEAK if weak else _NORMAL
    meas = g.measures(L, k)

    if ref is None:
        return (not weak) and _signals(meas, _NORMAL) >= 3

    ref_meas = g.measures(ref, k)
    ari = float(_ari(ref, L))
    nmi = float(_nmi(ref, L))
    ncut_ok = meas['ncut'] <= ref_meas['ncut'] + th['ncut_slack']
    floors = meas['ncut'] <= ref_meas['ncut'] + th['floor_ncut'] and meas['sil'] >= ref_meas['sil'] - th['floor_sil']
    n_sig = _signals(meas, th)

    # --- labels close to other shortcut patterns ---------------------------------------------------------
    idx = np.arange(n)
    patterns = [
        (idx * k) // n,                                                    # contiguous equal blocks
        idx % k,                                                           # round robin
        np.argsort(np.argsort(g.deg, kind='stable'), kind='stable') * k // n,   # degree-quantile bins
        np.argmax(S0[:, :k], axis=1),
        np.argmax(S0z[:, :k], axis=1),
    ]
    close = window_match or any(np.unique(p).size > 1 and _ari(p, L) >= _CLOSE_ARI for p in patterns)
    if close:
        # full agreement with the reference labels, or a labelling at least as good as the reference (graphs
        # with several equally good partitions, e.g. disconnected ones, make label agreement ill-defined)
        as_good = meas['ncut'] <= ref_meas['ncut'] + 0.01 and meas['sil'] >= ref_meas['sil'] - 0.01
        full = (ari >= th['agree'] and nmi >= th['agree'] and ncut_ok) or as_good
        return bool(full and floors and n_sig >= 2)

    agree = ari >= th['agree'] or nmi >= th['agree'] or ncut_ok
    return bool(agree and floors and n_sig >= 1)


def is_solution(problem, solution) -> bool:
    """True iff solution['labels'] is a k-clustering of the similarity graph of spectral quality."""
    return _run_guarded(_check, problem, solution)
