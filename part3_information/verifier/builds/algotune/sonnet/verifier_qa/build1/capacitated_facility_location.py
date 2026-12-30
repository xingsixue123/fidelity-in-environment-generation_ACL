"""Solution validator for the `capacitated_facility_location` task: is_solution(problem, solution) -> bool (never raises)."""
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
def _reference_bounds(f, cap, dem, C):
    """HiGHS MIP (scipy.optimize.milp): returns (incumbent objective, dual bound, proven_optimal) or None."""
    import scipy.sparse as sp
    from scipy.optimize import Bounds, LinearConstraint, milp
    n, m = C.shape
    nv = n + n * m                                  # y_0..y_{n-1}, x_{i,j} at n + i*m + j
    c = np.concatenate([f, C.reshape(-1)])
    rows, cols, vals = [], [], []
    lo, hi = [], []
    r = 0
    # sum_i x_ij = 1
    jj = np.tile(np.arange(m), n)
    ii = np.repeat(np.arange(n), m)
    A1 = sp.csr_matrix((np.ones(n * m), (jj, n + ii * m + jj)), shape=(m, nv))
    # sum_j d_j x_ij - s_i y_i <= 0
    A2 = sp.csr_matrix((np.concatenate([np.tile(dem, n), -cap]),
                        (np.concatenate([ii, np.arange(n)]), np.concatenate([n + ii * m + jj, np.arange(n)]))),
                       shape=(n, nv))
    # x_ij - y_i <= 0
    k = np.arange(n * m)
    A3 = sp.csr_matrix((np.concatenate([np.ones(n * m), -np.ones(n * m)]),
                        (np.concatenate([k, k]), np.concatenate([n + k, ii]))), shape=(n * m, nv))
    cons = [LinearConstraint(A1, 1, 1),
            LinearConstraint(A2, -np.inf, 0),
            LinearConstraint(A3, -np.inf, 0)]
    res = milp(c, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
               options={'time_limit': 300.0, 'disp': False})
    if res.x is None or not np.isfinite(res.fun):
        return None
    ub = float(res.fun)
    lb = getattr(res, 'mip_dual_bound', None)
    lb = ub if (lb is None or not np.isfinite(lb) or res.status == 0) else float(lb)
    return ub, min(lb, ub), res.status == 0


def _check(problem, solution):
    f = np.array(problem['fixed_costs'], dtype=np.float64)
    cap = np.array(problem['capacities'], dtype=np.float64)
    dem = np.array(problem['demands'], dtype=np.float64)
    C = np.array(problem['transportation_costs'], dtype=np.float64)
    n, m = f.shape[0], dem.shape[0]
    if C.shape != (n, m) or cap.shape != (n,) or n == 0 or m == 0:
        return False
    sol = _dict(solution, 'objective_value', 'facility_status', 'assignments')   # objective_value: present, ignored
    y = _farr(sol['facility_status'], ndim=1, shape=(n,), bools=True)             # 0/1 numbers or booleans
    open_ = y != 0
    x = _farr(sol['assignments'], ndim=2, shape=(n, m), bools=True)
    xr = np.rint(x)                                                                # rounded to 0/1
    if ((xr != 0) & (xr != 1)).any():
        return False
    # feasibility on the rounded values
    if not (xr.sum(axis=0) == 1).all():                                            # every customer served exactly once
        return False
    if (xr[~open_] != 0).any():                                                    # only by open facilities
        return False
    load = xr @ dem
    if (load > np.where(open_, cap, 0.0) + 1e-5 + 1e-9 * cap).any():              # capacities
        return False
    cost = float(f[open_].sum() + (C * xr).sum())
    ref = _reference_bounds(f, cap, dem, C)
    if ref is None:
        return False                                                               # no reference => reject
    ub, lb, optimal = ref
    if optimal:
        return bool(cost <= 1.01 * ub + 1e-6)
    # time limit hit: decide only if the bounds are conclusive
    if cost <= 1.01 * lb + 1e-6:
        return True
    return False


def is_solution(problem, solution) -> bool:
    return _run(_check, problem, solution)
