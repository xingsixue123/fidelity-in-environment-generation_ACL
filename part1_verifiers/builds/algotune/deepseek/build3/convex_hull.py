"""Validator for the 2D Convex Hull task."""
import numpy as np


def _as_int_vertices(values, n):
    verts = []
    for v in values:
        if isinstance(v, (bool, np.bool_)):
            return None
        fv = float(v)
        if not np.isfinite(fv) or abs(fv - round(fv)) > 1e-9:
            return None
        iv = int(round(fv))
        if iv < 0 or iv >= n:
            return None
        verts.append(iv)
    return verts


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2:
            return False
        verts = _as_int_vertices(solution["hull_vertices"], len(pts))
        hull_pts = np.asarray(solution["hull_points"], dtype=float)
        if verts is None or hull_pts.ndim != 2 or hull_pts.shape[1] != 2:
            return False
        if len(verts) != len(hull_pts) or len(verts) < 3:
            return False
        if not np.all(np.isfinite(hull_pts)):
            return False
        if len(set(verts)) != len(verts):
            return False

        scale = max(1.0, float(np.max(np.abs(pts))))
        match_tol = 1e-7 * scale

        # hull_points must be exactly the listed input points.
        polygon = pts[verts]
        if np.max(np.abs(polygon - hull_pts)) > match_tol:
            return False

        m = len(polygon)
        # Positive signed area -> counter-clockwise orientation.
        area2 = 0.0
        for i in range(m):
            x1, y1 = polygon[i]
            x2, y2 = polygon[(i + 1) % m]
            area2 += x1 * y2 - x2 * y1
        if area2 <= 1e-12 * scale * scale:
            return False

        # Strict convexity: every consecutive turn is to the left (no 180 deg).
        for i in range(m):
            a = polygon[i]
            b = polygon[(i + 1) % m]
            c = polygon[(i + 2) % m]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if cross <= 1e-12 * scale * scale:
                return False

        # Every input point must lie on or inside the CCW polygon.
        for i in range(m):
            a = polygon[i]
            b = polygon[(i + 1) % m]
            edge = b - a
            rel = pts - a
            cross = edge[0] * rel[:, 1] - edge[1] * rel[:, 0]
            if np.min(cross) < -1e-9 * scale * scale:
                return False
        return True
    except Exception:
        return False
