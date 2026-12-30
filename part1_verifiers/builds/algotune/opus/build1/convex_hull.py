"""Validator for convex_hull.

A solution is accepted iff
  * it is a dict with "hull_vertices" (distinct valid point indices, >= 3 of them) and "hull_points"
    (coordinates equal to points[hull_vertices] up to 1e-9 relative),
  * the vertices form a strictly convex polygon in counter-clockwise order (every turn is a left turn; exactly
    collinear vertices, i.e. 180-degree angles, are rejected; tiny negative turns at rounding level are tolerated;
    total turning = 2*pi so the polygon is simple), any starting vertex is fine,
  * every input point lies inside the polygon or on its boundary (distance tolerance 1e-9 * coordinate scale).
"""
import math
import numbers
import warnings

import numpy as np

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False


_COORD_RTOL = 1e-9   # hull_points vs points[hull_vertices]
_DIST_RTOL = 1e-9    # containment tolerance (distance, relative to the coordinate scale)
_TURN_EPS = 64 * np.finfo(float).eps   # rounding-level tolerance for the sign of a turn


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    if P.ndim != 2 or P.shape[1] != 2 or P.shape[0] < 3 or not np.all(np.isfinite(P)):
        return False
    N = P.shape[0]
    if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
        return False

    idx = _as_int_array(solution["hull_vertices"], ndim=1)
    if idx is None:
        return False
    h = idx.size
    if h < 3 or np.any(idx < 0) or np.any(idx >= N) or np.unique(idx).size != h:
        return False
    V = P[idx]

    scale = max(1.0, float(np.max(np.abs(P))))
    hp = _as_real_array(solution["hull_points"], shape=(h, 2))
    if hp is None or np.any(np.abs(hp - V) > _COORD_RTOL * scale):
        return False

    # ---- strict convexity and counter-clockwise orientation -----------------------------------
    E = np.roll(V, -1, axis=0) - V                      # edge i: V[i] -> V[i+1]
    En = np.roll(E, -1, axis=0)                         # edge i+1
    cross = E[:, 0] * En[:, 1] - E[:, 1] * En[:, 0]     # turn at vertex i+1
    dot = E[:, 0] * En[:, 0] + E[:, 1] * En[:, 1]
    elen = np.hypot(E[:, 0], E[:, 1])
    if np.any(elen == 0):
        return False
    bound = _TURN_EPS * elen * np.roll(elen, -1)
    if np.any(cross < -bound) or np.any(cross == 0.0):
        return False                                    # reflex or exactly flat (180 degree) vertex
    turning = float(np.sum(np.arctan2(cross, dot)))
    if abs(turning - 2.0 * math.pi) > 1e-6:
        return False                                    # clockwise / self-overlapping polygon

    # ---- containment of all points (fan triangulation from V[0] + binary search) --------------
    tol = _DIST_RTOL * scale
    V0 = V[0]
    R = V[1:] - V0                                      # rays to V[1..h-1]
    r1 = R[0]
    theta = np.arctan2(r1[0] * R[:, 1] - r1[1] * R[:, 0], r1[0] * R[:, 0] + r1[1] * R[:, 1])
    if np.any(np.diff(theta) < -1e-12):
        return False                                    # not a convex fan (should not happen after checks above)
    Q = P - V0
    tp = np.arctan2(r1[0] * Q[:, 1] - r1[1] * Q[:, 0], r1[0] * Q[:, 0] + r1[1] * Q[:, 1])
    # wedge k is between V[k] and V[k+1] (k = 1 .. h-2); theta[j] belongs to V[j+1]
    k = np.searchsorted(theta, tp, side="right")        # number of rays with angle <= tp
    k = np.clip(k, 1, h - 2)

    def outside(edge_idx):
        a = V[edge_idx]
        b = V[(edge_idx + 1) % h]
        e = b - a
        c = e[:, 0] * (P[:, 1] - a[:, 1]) - e[:, 1] * (P[:, 0] - a[:, 0])
        return c < -tol * np.hypot(e[:, 0], e[:, 1])

    zeros = np.zeros(N, dtype=np.int64)
    for edge_idx in (zeros, zeros + (h - 1), k - 1, k, np.minimum(k + 1, h - 1)):
        if np.any(outside(edge_idx)):
            return False
    return True
