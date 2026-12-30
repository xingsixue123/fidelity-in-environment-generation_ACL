"""Validator for the convex_hull task.

The answer must be a dict with
  * "hull_vertices": >= 3 distinct indices into points (ints, or integral floats cast to int; bools reject),
  * "hull_points": the matching coordinates, |hull_points - points[hull_vertices]| <= 1e-6 + 1e-5 |points| .
The polygon tests run on hull_points:
  * convex and counter-clockwise: the cross product of every pair of consecutive edges must be >= 0 (no
    tolerance; a zero cross product, i.e. a vertex lying on an edge, is fine), the signed area must be positive
    and the total turning angle must be 2*pi (the boundary winds exactly once, so self-overlapping "star" orders
    of hull vertices are rejected);
  * containment: every input point q satisfies (p2 - p1) x (q - p1) >= -1e-9 for every hull edge (p1, p2)
    (checked exactly for convex polygons via the angular sector of q, O(n log h)).
A polygon whose vertices are input points and that contains all points is the convex hull, so no comparison with
a reference hull is needed; collinear boundary points may be listed or omitted, any starting vertex is fine.
"""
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

_CONTAIN_TOL = 1e-9
_CHUNK = 200_000


def _contains_all(H, pts):
    h = H.shape[0]
    c = H.mean(axis=0)
    theta = np.arctan2(H[:, 1] - c[1], H[:, 0] - c[0])
    start = int(np.argmin(theta))
    Hs = np.roll(H, -start, axis=0)
    th = np.roll(theta, -start)
    if np.all(np.diff(th) > 0):
        E = np.roll(Hs, -1, axis=0) - Hs                      # edge j: Hs[j] -> Hs[j+1]
        for a in range(0, pts.shape[0], _CHUNK):
            q = pts[a:a + _CHUNK]
            phi = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
            j = (np.searchsorted(th, phi, side='right') - 1) % h
            worst = np.full(q.shape[0], np.inf)
            for off in (-1, 0, 1):                              # sector edge and its neighbours
                e = (j + off) % h
                cr = E[e, 0] * (q[:, 1] - Hs[e, 1]) - E[e, 1] * (q[:, 0] - Hs[e, 0])
                np.minimum(worst, cr, out=worst)
            if np.any(worst < -_CONTAIN_TOL):
                return False
        return True
    # Fallback (numerically degenerate polygon): brute force over all edges.
    E = np.roll(H, -1, axis=0) - H
    step = max(1, 4_000_000 // h)
    for a in range(0, pts.shape[0], step):
        q = pts[a:a + step]
        cr = E[None, :, 0] * (q[:, None, 1] - H[None, :, 1]) - E[None, :, 1] * (q[:, None, 0] - H[None, :, 0])
        if np.any(cr < -_CONTAIN_TOL):
            return False
    return True


def _check(problem, solution):
    pts = np.array(problem['points'], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2 or not np.all(np.isfinite(pts)):
        return False
    n = pts.shape[0]
    if not _is_dict(solution):
        return False
    hv = _as_int(_get(solution, 'hull_vertices'), 1, allow_integral_float=True)
    if hv is None or hv.shape[0] < 3:
        return False
    if np.any(hv < 0) or np.any(hv >= n) or np.unique(hv).shape[0] != hv.shape[0]:
        return False
    h = hv.shape[0]
    H = _as_real(_get(solution, 'hull_points'), 2, shape=(h, 2))
    if H is None:
        return False
    ref_pts = pts[hv]
    if np.any(np.abs(H - ref_pts) > 1e-6 + 1e-5 * np.abs(ref_pts)):
        return False
    E = np.roll(H, -1, axis=0) - H              # edge i: H[i] -> H[i+1]
    En = np.roll(E, -1, axis=0)                 # edge i+1
    cross = E[:, 0] * En[:, 1] - E[:, 1] * En[:, 0]
    if np.any(cross < 0):
        return False
    dot = E[:, 0] * En[:, 0] + E[:, 1] * En[:, 1]
    turning = float(np.sum(np.arctan2(cross, dot)))
    if abs(turning - 2.0 * np.pi) > 1e-6:
        return False
    Hn = np.roll(H, -1, axis=0)
    area2 = float(np.sum(H[:, 0] * Hn[:, 1] - H[:, 1] * Hn[:, 0]))
    if not area2 > 0:
        return False
    return _contains_all(H, pts)


def is_solution(problem, solution) -> bool:
    """True iff hull_vertices/hull_points describe a CCW convex polygon of input points containing all points."""
    return _run_guarded(_check, problem, solution)
