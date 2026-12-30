"""Validator for the 2-D convex hull task."""
import numpy as np


def _int_index_array(v):
    """1-D integer array (no bools / floats) or None."""
    if isinstance(v, (str, bytes, dict, set)) or v is None:
        return None
    a = np.asarray(v)
    if a.ndim != 1 or a.dtype.kind not in "iu":
        return None
    return a.astype(np.int64)


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3 or not np.all(np.isfinite(pts)):
            return False
        N = pts.shape[0]

        if not hasattr(solution, "keys") or "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        hv = _int_index_array(solution["hull_vertices"])
        if hv is None:
            return False
        k = hv.size
        if k < 3 or hv.min() < 0 or hv.max() >= N or np.unique(hv).size != k:
            return False

        hp_raw = solution["hull_points"]
        if isinstance(hp_raw, (str, bytes, dict, set)) or hp_raw is None:
            return False
        hp = np.asarray(hp_raw)
        if hp.shape != (k, 2) or hp.dtype.kind not in "iuf":
            return False
        hp = hp.astype(np.float64)
        P = pts[hv]
        scale = max(float(np.abs(pts).max()), float(np.ptp(pts, axis=0).max()), 1e-300)
        if not np.all(np.isfinite(hp)) or np.abs(hp - P).max() > 1e-9 * max(1.0, scale):
            return False

        # ---- hull polygon must be strictly convex, counter-clockwise, winding once
        Pn = np.roll(P, -1, axis=0)
        Pp = np.roll(P, 1, axis=0)
        e = Pn - P                       # edge i : P[i] -> P[i+1]
        elen = np.hypot(e[:, 0], e[:, 1])
        if np.any(elen <= 0):
            return False
        ein = P - Pp                     # edge into vertex i
        cr = ein[:, 0] * e[:, 1] - ein[:, 1] * e[:, 0]
        # distance of vertex i outside chord (P[i-1], P[i+1])
        chord = Pn - Pp
        clen = np.hypot(chord[:, 0], chord[:, 1])
        if np.any(clen <= 0):
            return False
        bulge = cr / clen
        if np.any(bulge <= 1e-14 * scale):
            return False                 # clockwise, reflex or collinear (180 degree) vertex
        dot = ein[:, 0] * e[:, 0] + ein[:, 1] * e[:, 1]
        turn = np.arctan2(cr, dot)
        if abs(float(turn.sum()) - 2.0 * np.pi) > 1e-6:
            return False                 # winds more than once

        # ---- every input point lies inside / on the polygon
        eps = 1e-12 * scale
        o = P.mean(axis=0)
        va = np.arctan2(P[:, 1] - o[1], P[:, 0] - o[0])
        s0 = int(np.argmin(va))
        order = (np.arange(k) + s0) % k          # vertices in increasing angle
        va_sorted = va[order]
        if np.any(np.diff(va_sorted) <= 0):
            return False
        pa = np.arctan2(pts[:, 1] - o[1], pts[:, 0] - o[0])
        pos = np.searchsorted(va_sorted, pa, side="right") - 1   # -1 -> wraps to last wedge
        pos = np.where(pos < 0, k - 1, pos)
        for shift in (0, -1, 1):
            w = order[(pos + shift) % k]
            V = P[w]
            ee = e[w]
            d = pts - V
            sd = ee[:, 0] * d[:, 1] - ee[:, 1] * d[:, 0]
            if np.any(sd < -eps * elen[w]):
                return False
        return True
    except Exception:
        return False
