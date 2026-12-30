"""Solution validator for the `convex_hull` task: is_solution(problem, solution) -> bool (never raises)."""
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
def _check(problem, solution):
    P = np.array(problem['points'], dtype=np.float64)
    if P.ndim != 2 or P.shape[1] != 2 or P.shape[0] < 3 or not np.isfinite(P).all():
        return False
    N = P.shape[0]
    sol = _dict(solution, 'hull_vertices', 'hull_points')
    v = _iarr(sol['hull_vertices'], ndim=1, integral_floats=True)     # integral floats are cast to int
    h = v.shape[0]
    if h < 3 or v.min() < 0 or v.max() >= N or np.unique(v).shape[0] != h:
        return False
    H = _farr(sol['hull_points'], shape=(h, 2))                       # must be consistent with hull_vertices
    if not np.allclose(H, P[v], rtol=1e-5, atol=1e-6):
        return False
    if np.unique(H, axis=0).shape[0] != h:
        return False
    # convexity / counter-clockwise order on hull_points: no tolerance, a clockwise (reflex) turn rejects,
    # a zero turn (vertex exactly on an edge) is fine
    E = np.roll(H, -1, axis=0) - H
    E2 = np.roll(E, -1, axis=0)
    cross = E[:, 0] * E2[:, 1] - E[:, 1] * E2[:, 0]
    if (cross < 0).any():
        return False
    area2 = float(np.sum(H[:, 0] * np.roll(H[:, 1], -1) - np.roll(H[:, 0], -1) * H[:, 1]))
    if not area2 > 0:
        return False
    # the boundary must wind exactly once (rules out star polygons, repeated laps)
    turn = float(np.arctan2(cross, E[:, 0] * E2[:, 0] + E[:, 1] * E2[:, 1]).sum())
    if abs(turn - 2.0 * math.pi) > 1e-6:
        return False
    # containment: every input point is on the left of (or on) every hull edge
    CH = max(1, int(4_000_000 // N))
    for a in range(0, h, CH):
        b = min(h, a + CH)
        p1 = H[a:b]
        d = E[a:b]
        cr = d[:, 0:1] * (P[None, :, 1] - p1[:, 1:2]) - d[:, 1:2] * (P[None, :, 0] - p1[:, 0:1])
        if (cr < -1e-9).any():
            return False
    return True


def is_solution(problem, solution) -> bool:
    return _run(_check, problem, solution)
