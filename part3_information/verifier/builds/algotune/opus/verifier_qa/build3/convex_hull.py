"""Validator for the convex_hull task.

{"hull_vertices": indices, "hull_points": coordinates}.  Checked:
  * hull_vertices: >= 3 distinct indices in range (integral floats are cast
    to int; other floats and bools rejected);
  * hull_points: h x 2 finite reals matching points[hull_vertices] (np.allclose,
    rtol 1e-5, atol 1e-6); the geometric tests below run on hull_points;
  * convexity without tolerance: the cross product of consecutive edges must
    not be negative at any vertex (zero = a vertex lying on an edge is fine);
  * counter-clockwise, simple, winding once: positive signed area and polar
    angles around the vertex centroid strictly increasing once around (this
    rejects clockwise order, self-overlapping "star" orders and reversals);
  * containment: no input point q has (p2 - p1) x (q - p1) < -1e-9 for an
    edge (p1, p2); each point is tested against the edge of the angular wedge
    it lies in and the neighbouring edges (exact for a convex polygon).
"""
import numpy as np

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



def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    pts = np.array(_get(problem, "points"), dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3 or not np.all(np.isfinite(pts)):
        return False
    n = pts.shape[0]
    hv = _int_array(_get(solution, "hull_vertices"), 1, allow_integral_float=True)
    hp = _real_array(_get(solution, "hull_points"), 2)
    if hv is None or hp is None:
        return False
    h = hv.shape[0]
    if h < 3 or hp.shape != (h, 2):
        return False
    if hv.min() < 0 or hv.max() >= n or np.unique(hv).size != h:
        return False
    if not np.allclose(hp, pts[hv], rtol=1e-5, atol=1e-6):
        return False

    # convexity: cross(e_{i-1}, e_i) >= 0 at every vertex
    e = np.roll(hp, -1, axis=0) - hp  # e[i] = hp[i+1] - hp[i]
    ep = np.roll(e, 1, axis=0)        # ep[i] = e[i-1]
    turn = ep[:, 0] * e[:, 1] - ep[:, 1] * e[:, 0]
    if np.any(turn < 0):
        return False
    # counter-clockwise with positive area
    area2 = float(np.sum(hp[:, 0] * np.roll(hp[:, 1], -1) - np.roll(hp[:, 0], -1) * hp[:, 1]))
    if not area2 > 0:
        return False
    # polar angles around the centroid must increase strictly, winding once
    c = hp.mean(axis=0)
    ang = np.arctan2(hp[:, 1] - c[1], hp[:, 0] - c[0])
    dang = np.mod(np.roll(ang, -1) - ang, 2 * np.pi)
    if np.any(dang <= 0) or abs(float(np.sum(dang)) - 2 * np.pi) > 1e-6:
        return False

    # containment
    start = int(np.argmin(ang))
    order = np.roll(np.arange(h), -start)
    V = hp[order]
    th = ang[order]
    if np.any(np.diff(th) <= 0):
        return False
    E = np.roll(V, -1, axis=0) - V  # edge j: V[j] -> V[j+1]
    phi = np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0])
    j = np.searchsorted(th, phi, side="right") - 1
    j = np.where(j < 0, h - 1, j)
    for off in (-1, 0, 1):
        jj = np.mod(j + off, h)
        cr = E[jj, 0] * (pts[:, 1] - V[jj, 1]) - E[jj, 1] * (pts[:, 0] - V[jj, 0])
        if np.any(cr < -1e-9):
            return False
    return True
