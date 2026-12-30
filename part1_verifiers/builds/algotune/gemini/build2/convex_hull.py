import math
import numpy as np
from scipy.spatial import ConvexHull, QhullError


def _parse_int_list(obj):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.integer):
            return None
        return [int(x) for x in obj.tolist()]
    if isinstance(obj, (list, tuple)):
        out = []
        for item in obj:
            if isinstance(item, (bool, np.bool_)):
                return None
            if isinstance(item, (int, np.integer)):
                out.append(int(item))
            else:
                return None
        return out
    return None


def _parse_points_2d(obj):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2 or obj.shape[1] != 2:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        arr = obj.astype(np.float64)
    elif isinstance(obj, (list, tuple)):
        rows = []
        for row in obj:
            if isinstance(row, np.ndarray):
                if row.ndim != 1 or row.shape[0] != 2:
                    return None
                if row.dtype == np.bool_ or not np.issubdtype(row.dtype, np.number) or np.issubdtype(row.dtype, np.complexfloating):
                    return None
                rows.append(row.astype(np.float64))
            elif isinstance(row, (list, tuple)):
                if len(row) != 2:
                    return None
                vals = []
                for v in row:
                    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
                        return None
                    vals.append(float(v))
                rows.append(vals)
            else:
                return None
        arr = np.array(rows, dtype=np.float64).reshape((len(rows), 2))
    else:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _point_in_ccw_convex_polygon_batch(pts: np.ndarray, poly: np.ndarray, tol: float) -> bool:
    """Check if all points in `pts` lie inside or within `tol` of the boundary of CCW convex polygon `poly`."""
    m = poly.shape[0]
    edges = np.roll(poly, -1, axis=0) - poly
    edge_lens = np.linalg.norm(edges, axis=1)
    if np.any(edge_lens <= 1e-12):
        return False

    if pts.shape[0] * m <= 2_000_000:
        # Vectorized signed distance to every directed edge: cross(edge, p - poly) / ||edge||
        # Shape: (n_pts, m)
        dx = pts[:, None, 0] - poly[None, :, 0]
        dy = pts[:, None, 1] - poly[None, :, 1]
        signed_dist = (edges[None, :, 0] * dy - edges[None, :, 1] * dx) / edge_lens[None, :]
        return bool(np.all(signed_dist >= -tol))

    # O((n + m) log m) check via polar angles around interior centroid
    centroid = np.mean(poly, axis=0)
    v_poly = poly - centroid
    ang_poly = np.arctan2(v_poly[:, 1], v_poly[:, 0])
    # Rotate so angles are monotonically increasing
    min_idx = int(np.argmin(ang_poly))
    poly_r = np.roll(poly, -min_idx, axis=0)
    ang_r = np.roll(ang_poly, -min_idx)
    # Unwrap to strictly increasing
    for i in range(1, m):
        if ang_r[i] < ang_r[i - 1]:
            ang_r[i] += 2.0 * math.pi

    v_pts = pts - centroid
    ang_pts = np.arctan2(v_pts[:, 1], v_pts[:, 0])
    ang_pts = np.where(ang_pts < ang_r[0], ang_pts + 2.0 * math.pi, ang_pts)

    idx = np.searchsorted(ang_r, ang_pts, side="right") - 1
    idx = np.clip(idx, 0, m - 1)
    # Check candidate edge idx and neighbors (idx-1, idx+1) for boundary precision
    for offset in (0, -1, 1):
        e_idx = (idx + offset) % m
        p0 = poly_r[e_idx]
        p1 = poly_r[(e_idx + 1) % m]
        e = p1 - p0
        elen = np.linalg.norm(e, axis=1)
        sdist = (e[:, 0] * (pts[:, 1] - p0[:, 1]) - e[:, 1] * (pts[:, 0] - p0[:, 0])) / elen
        if offset == 0:
            if not np.all(sdist >= -tol):
                return False
        else:
            # All edges of a convex polygon must also have non-negative signed distance
            if not np.all(sdist >= -tol):
                return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "points" not in problem:
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False

        points = np.asarray(problem["points"], dtype=np.float64)
        if points.ndim != 2 or points.shape[1] != 2 or not np.all(np.isfinite(points)):
            return False
        n = points.shape[0]

        hull_vertices = _parse_int_list(solution["hull_vertices"])
        hull_points = _parse_points_2d(solution["hull_points"])
        if hull_vertices is None or hull_points is None:
            return False

        m = len(hull_vertices)
        if hull_points.shape[0] != m:
            return False

        if n == 0:
            return bool(m == 0)

        # Indices valid and distinct (also forbids repeating the first vertex at the end)
        if any(idx < 0 or idx >= n for idx in hull_vertices):
            return False
        if len(set(hull_vertices)) != m:
            return False

        # Consistency between hull_vertices and hull_points
        selected_pts = points[hull_vertices]
        if not np.allclose(hull_points, selected_pts, rtol=1e-7, atol=1e-7):
            return False

        bbox_span = float(np.linalg.norm(np.max(points, axis=0) - np.min(points, axis=0)))
        scale = max(1.0, bbox_span)

        try:
            ref_hull = ConvexHull(points)
        except QhullError:
            # Degenerate (all points collinear or < 3 unique points)
            if m == 0:
                return False
            # Endpoints of line segment / single unique point
            uniq = np.unique(points, axis=0)
            if len(uniq) == 1:
                return bool(m == 1)
            if len(uniq) == 2:
                return bool(m == 2 and np.linalg.norm(hull_points[0] - hull_points[1]) > 1e-12)
            # Collinear >= 3 points: extreme two endpoints
            p0 = uniq[0]
            diffs = uniq - p0
            d = diffs[np.argmax(np.linalg.norm(diffs, axis=1))]
            proj = diffs @ d
            e1 = uniq[int(np.argmin(proj))]
            e2 = uniq[int(np.argmax(proj))]
            if m != 2:
                return False
            return bool(
                (np.allclose(hull_points[0], e1, atol=1e-7) and np.allclose(hull_points[1], e2, atol=1e-7))
                or (np.allclose(hull_points[0], e2, atol=1e-7) and np.allclose(hull_points[1], e1, atol=1e-7))
            )

        if m < 3:
            return False

        # Strict CCW convexity and simple polygon (winding number == 1)
        prev_pts = np.roll(selected_pts, 1, axis=0)
        next_pts = np.roll(selected_pts, -1, axis=0)
        e_prev = selected_pts - prev_pts
        e_next = next_pts - selected_pts
        len_prev = np.linalg.norm(e_prev, axis=1)
        len_next = np.linalg.norm(e_next, axis=1)
        if np.any(len_prev <= 1e-12 * scale) or np.any(len_next <= 1e-12 * scale):
            return False

        cross = e_prev[:, 0] * e_next[:, 1] - e_prev[:, 1] * e_next[:, 0]
        dot = e_prev[:, 0] * e_next[:, 0] + e_prev[:, 1] * e_next[:, 1]
        sin_turn = cross / (len_prev * len_next)
        # Strictly convex (all internal angles < 180 deg) and CCW
        if np.any(sin_turn <= 1e-11):
            return False

        turn_angles = np.arctan2(cross, dot)
        if np.any(turn_angles <= 0.0):
            return False
        if not math.isclose(float(np.sum(turn_angles)), 2.0 * math.pi, rel_tol=1e-5, abs_tol=1e-5):
            return False

        # Compare against reference ConvexHull (up to cyclic rotation)
        ref_pts = points[ref_hull.vertices]
        if m == len(ref_pts):
            dists = np.linalg.norm(selected_pts - ref_pts[0], axis=1)
            shift = int(np.argmin(dists))
            rolled = np.roll(selected_pts, -shift, axis=0)
            if np.allclose(rolled, ref_pts, rtol=1e-6, atol=1e-6 * scale):
                return True

        # Fallback if nearly-collinear edge vertices differ at floating-point boundary:
        # Since every vertex of selected_pts is in `points`, selected_pts is already inside ref_hull.
        # Verify every reference extreme vertex is inside or on boundary of selected_pts.
        tol = 1e-6 * scale
        if not _point_in_ccw_convex_polygon_batch(ref_pts, selected_pts, tol=tol):
            return False
        # Also verify areas match closely (guards against missing extreme vertices)
        cand_area = 0.5 * abs(
            float(np.sum(selected_pts[:, 0] * next_pts[:, 1] - selected_pts[:, 1] * next_pts[:, 0]))
        )
        ref_area = float(ref_hull.volume)  # in 2D, ConvexHull.volume is area
        if not math.isclose(cand_area, ref_area, rel_tol=1e-6, abs_tol=1e-6 * scale * scale):
            return False

        return True
    except Exception:
        return False
