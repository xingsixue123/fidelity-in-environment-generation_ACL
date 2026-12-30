"""Validator for the convex_hull task (self-contained; numpy only)."""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    """Strict conversion of list/tuple/ndarray of real numbers to a finite float64 array (None if invalid)."""
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _int_indices(x):
    """Integer index vector; integral floats are accepted (cast to int); bools/strings/objects are not."""
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.dtype.kind in 'iu':
        return a.astype(np.int64)
    if a.dtype.kind == 'f':
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)) or np.any(np.abs(a) > 2 ** 52):
            return None
        return a.astype(np.int64)
    return None


def _outside_bruteforce(P, E, pts):
    h = len(P)
    chunk = max(1, int(4_000_000 // max(h, 1)))
    for s in range(0, len(pts), chunk):
        q = pts[s:s + chunk]
        cr = E[:, 0:1] * (q[None, :, 1] - P[:, 1:2]) - E[:, 1:2] * (q[None, :, 0] - P[:, 0:1])
        if np.any(cr < -1e-9):
            return True
    return False


def _outside_wedge(P, E, pts):
    """O(n log h) containment test for a verified convex CCW polygon (checks the wedge edge and its two neighbours)."""
    h = len(P)
    c = P.mean(axis=0)
    ang = np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0])
    # angles are increasing (CCW) cyclically; rotate so they start at the minimum
    k0 = int(np.argmin(ang))
    order = (np.arange(h) + k0) % h
    ang_s = ang[order]
    chunk = 1_000_000
    for s in range(0, len(pts), chunk):
        q = pts[s:s + chunk]
        qa = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
        pos = np.searchsorted(ang_s, qa, side='right') - 1  # wedge index in rotated order, -1 => wraps to last wedge
        pos = np.where(pos < 0, h - 1, pos)
        w = order[pos]
        for off in (-1, 0, 1):
            e = (w + off) % h
            cr = E[e, 0] * (q[:, 1] - P[e, 1]) - E[e, 1] * (q[:, 0] - P[e, 0])
            if np.any(cr < -1e-9):
                return True
    return False


def _check(problem, solution):
    pts = np.array(problem['points'], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2 or len(pts) < 3 or not np.all(np.isfinite(pts)):
        return False
    n = len(pts)
    if not isinstance(solution, dict):
        return False
    hv = dict.get(solution, 'hull_vertices')
    hp = dict.get(solution, 'hull_points')
    if hv is None or hp is None:
        return False
    v = _int_indices(hv)
    if v is None or len(v) < 3:
        return False
    if v.min() < 0 or v.max() >= n or len(np.unique(v)) != len(v):
        return False
    P = _real(hp)
    if P is None or P.ndim != 2 or P.shape != (len(v), 2):
        return False
    ref = pts[v]
    if np.any(np.abs(P - ref) > 1e-6 + 1e-5 * np.abs(ref)):
        return False
    h = len(P)
    E = np.roll(P, -1, axis=0) - P  # edge i: P[i] -> P[i+1]
    if np.any((E[:, 0] == 0) & (E[:, 1] == 0)):
        return False
    E2 = np.roll(E, -1, axis=0)  # edge i+1
    cross = E[:, 0] * E2[:, 1] - E[:, 1] * E2[:, 0]
    dot = E[:, 0] * E2[:, 0] + E[:, 1] * E2[:, 1]
    if np.any(cross < 0):  # no tolerance: any clockwise / reflex turn rejects; zero (180 degrees) is fine
        return False
    if np.any((cross == 0) & (dot < 0)):  # the boundary doubles back on itself
        return False
    # signed area must be positive (counter-clockwise) and the boundary must wind exactly once
    area2 = np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    if not area2 > 0:
        return False
    turning = np.sum(np.arctan2(cross, dot))
    if abs(turning - 2 * np.pi) > 1e-6:
        return False
    # containment of all input points
    if h * n <= 20_000_000:
        if _outside_bruteforce(P, E, pts):
            return False
    else:
        if _outside_wedge(P, E, pts):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
