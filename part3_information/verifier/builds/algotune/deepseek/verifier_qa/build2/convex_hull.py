"""Validator for the convex_hull task."""
import numpy as np


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or 'points' not in problem:
            return False
        pts = np.asarray(problem['points'], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] == 0:
            return False
        if not np.all(np.isfinite(pts)):
            return False
        if not isinstance(solution, dict):
            return False
        if 'hull_vertices' not in solution or 'hull_points' not in solution:
            return False
        hv = solution['hull_vertices']
        hp = solution['hull_points']
        if not _is_seq(hv) or not _is_seq(hp):
            return False
        arr_hv = np.asarray(hv)
        if arr_hv.ndim != 1:
            return False
        n = pts.shape[0]
        verts = []
        for v in arr_hv.tolist():
            if isinstance(v, (bool, np.bool_)):
                return False
            if not isinstance(v, (int, float, np.integer, np.floating)):
                return False
            try:
                fv = float(v)
            except Exception:
                return False
            if not np.isfinite(fv):
                return False
            iv = int(round(fv))
            if abs(fv - iv) > 1e-9:
                return False
            if iv < 0 or iv >= n:
                return False
            verts.append(iv)
        m = len(verts)
        if m < 3 or len(set(verts)) != m:
            return False
        poly = _numeric_array(hp)
        if poly is None or poly.shape != (m, 2):
            return False
        if not np.all(np.isfinite(poly)):
            return False
        if not np.allclose(poly, pts[verts], rtol=1e-5, atol=1e-6):
            return False

        # Counter-clockwise orientation.
        area2 = np.sum(poly[:, 0] * np.roll(poly[:, 1], -1)
                       - np.roll(poly[:, 0], -1) * poly[:, 1])
        if not (area2 > 0.0):
            return False

        # No reflex turns.  Collinear consecutive edges are allowed (cross == 0).
        for i in range(m):
            a = poly[i]
            b = poly[(i + 1) % m]
            c = poly[(i + 2) % m]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if cross < 0.0:
                return False

        # Every original point must lie on or to the left of every CCW edge.
        for i in range(m):
            a = poly[i]
            b = poly[(i + 1) % m]
            ex = b[0] - a[0]
            ey = b[1] - a[1]
            cross = ex * (pts[:, 1] - a[1]) - ey * (pts[:, 0] - a[0])
            if np.any(cross < -1e-9):
                return False
        return True
    except Exception:
        return False
