"""Validator for the convex_hull task."""

from __future__ import annotations

import numpy as np
from scipy.spatial import ConvexHull, QhullError


def _parse_int_1d(obj) -> list[int] | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return None
        if np.issubdtype(obj.dtype, np.integer):
            return [int(v) for v in obj.tolist()]
        if obj.dtype == object:
            out = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                    return None
                out.append(int(v))
            return out
        return None

    out = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        out.append(int(v))
    return out


def _parse_points_2d(obj) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2 or obj.shape[1] != 2:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_) or obj.dtype == object:
            return None
        if np.iscomplexobj(obj) or not (
            np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer)
        ):
            return None
        arr = obj.astype(np.float64, copy=False)
        return arr if np.all(np.isfinite(arr)) else None

    rows = []
    for row in obj:
        if not isinstance(row, (list, tuple, np.ndarray)):
            return None
        if isinstance(row, np.ndarray):
            if row.ndim != 1 or row.shape[0] != 2 or row.dtype == np.bool_:
                return None
            vals = row.tolist()
        else:
            if len(row) != 2:
                return None
            vals = row
        a, b = vals[0], vals[1]
        if (
            isinstance(a, (bool, np.bool_))
            or isinstance(b, (bool, np.bool_))
            or not isinstance(a, (int, float, np.integer, np.floating))
            or not isinstance(b, (int, float, np.integer, np.floating))
        ):
            return None
        fa, fb = float(a), float(b)
        if not (np.isfinite(fa) and np.isfinite(fb)):
            return None
        rows.append((fa, fb))
    if not rows:
        return np.empty((0, 2), dtype=np.float64)
    return np.array(rows, dtype=np.float64)


def _is_cyclic_shift(a: list[int], b: list[int]) -> bool:
    if len(a) != len(b):
        return False
    if not a:
        return True
    first = b[0]
    try:
        pos = a.index(first)
    except ValueError:
        return False
    return a[pos:] + a[:pos] == b


def _all_points_inside_ccw_poly(poly: np.ndarray, pts: np.ndarray, tol: float) -> bool:
    """Check every point in pts lies on or to the left of every directed CCW edge of poly."""
    if pts.shape[0] == 0:
        return True
    edges = np.roll(poly, -1, axis=0) - poly  # (m, 2)
    edge_lens = np.linalg.norm(edges, axis=1)  # (m,)
    # Batch over points to keep memory O(m) even if pts is large.
    m = poly.shape[0]
    n = pts.shape[0]
    batch = max(1, min(n, 200000 // max(1, m)))
    for start in range(0, n, batch):
        sub = pts[start : start + batch]  # (B, 2)
        dx = sub[np.newaxis, :, 0] - poly[:, np.newaxis, 0]  # (m, B)
        dy = sub[np.newaxis, :, 1] - poly[:, np.newaxis, 1]  # (m, B)
        cross = edges[:, 0:1] * dy - edges[:, 1:2] * dx  # (m, B)
        if np.any(cross < -tol * edge_lens[:, np.newaxis]):
            return False
    return True


def is_solution(problem, solution) -> bool:
    """Validate 2D convex hull: strict CCW convex polygon enclosing all input points."""
    try:
        if not isinstance(problem, dict) or "points" not in problem:
            return False
        points = np.asarray(problem["points"], dtype=np.float64)
        if points.ndim != 2 or points.shape[1] != 2 or not np.all(np.isfinite(points)):
            return False
        n = points.shape[0]

        if not isinstance(solution, dict):
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False

        hv = _parse_int_1d(solution["hull_vertices"])
        hp = _parse_points_2d(solution["hull_points"])
        if hv is None or hp is None:
            return False

        m = len(hv)
        if hp.shape != (m, 2):
            return False

        # All indices must be valid, distinct (first point NOT repeated at the end).
        if any(idx < 0 or idx >= n for idx in hv):
            return False
        if len(set(hv)) != m:
            return False

        # Consistency between hull_vertices and hull_points.
        if m > 0:
            expected_pts = points[hv]
            if not np.allclose(hp, expected_pts, rtol=1e-6, atol=1e-8):
                return False

        if n == 0:
            return m == 0

        # Scale for geometric tolerances.
        pt_span = float(np.max(np.ptp(points, axis=0))) if n > 1 else 0.0
        scale = max(1.0, pt_span, float(np.max(np.abs(points))))

        # Compute reference convex hull.
        try:
            ref_hull = ConvexHull(points)
            ref_verts = ref_hull.vertices.tolist()
            ref_pts = points[ref_verts]
        except QhullError:
            # Degenerate collinear or < 3 points case.
            unique_pts = np.unique(points, axis=0)
            if len(unique_pts) == 1:
                return m == 1
            # Collinear points: valid hull consists of the two extreme endpoints.
            if m != 2:
                return False
            d_cand = float(np.linalg.norm(hp[1] - hp[0]))
            # Max pairwise distance along line direction.
            centered = points - points[0]
            _, _, vt = np.linalg.svd(centered, full_matrices=False)
            proj = centered @ vt[0]
            d_max = float(np.max(proj) - np.min(proj))
            return bool(abs(d_cand - d_max) <= 1e-6 * scale)

        # Non-degenerate 2D hull must have at least 3 vertices.
        if m < 3:
            return False

        # Verify strict CCW convexity and winding number == 1 (non-self-intersecting).
        edges = np.roll(hp, -1, axis=0) - hp  # e_i = h_{i+1} - h_i
        edge_lens = np.linalg.norm(edges, axis=1)
        if np.any(edge_lens <= 1e-12 * scale):
            return False

        prev_edges = np.roll(edges, 1, axis=0)
        prev_lens = np.roll(edge_lens, 1)
        cross = prev_edges[:, 0] * edges[:, 1] - prev_edges[:, 1] * edges[:, 0]
        dot = prev_edges[:, 0] * edges[:, 0] + prev_edges[:, 1] * edges[:, 1]

        # All turns must be strictly counter-clockwise (internal angles < 180 degrees).
        if np.any(cross <= 0.0):
            return False

        # Total exterior turning angle must equal 2*pi (rejects self-intersecting star polygons).
        angles = np.arctan2(cross, dot)
        if np.any(angles <= 0.0) or abs(float(np.sum(angles)) - 2.0 * np.pi) > 1e-4:
            return False

        # Fast path: exact cyclic shift of scipy.spatial.ConvexHull vertices.
        if _is_cyclic_shift(hv, ref_verts):
            return True

        # General path (handles duplicate point indices or near-collinear boundary points):
        # Reject redundant collinear vertices (internal angle ~ 180 deg).
        sin_angles = cross / (prev_lens * edge_lens)
        if np.any(sin_angles <= 1e-9):
            return False

        # Candidate polygon and reference hull must enclose each other (same convex set).
        tol_geom = 1e-6 * scale
        if not _all_points_inside_ccw_poly(hp, ref_pts, tol_geom):
            return False
        if not _all_points_inside_ccw_poly(ref_pts, hp, tol_geom):
            return False

        return True
    except Exception:
        return False
