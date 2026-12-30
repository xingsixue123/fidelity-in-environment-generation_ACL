"""Validator for convex_hull."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.spatial import ConvexHull


def _parse_int_1d(obj: Any) -> list[int] | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or not np.issubdtype(obj.dtype, np.integer):
            return None
        return [int(v) for v in obj.tolist()]
    out: list[int] = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        out.append(int(v))
    return out


def _parse_real_2d(obj: Any, expected_cols: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2 or arr.shape[1] != expected_cols:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        for row in obj:
            if not isinstance(row, (list, tuple, np.ndarray)):
                return None
            if isinstance(row, (list, tuple)):
                for val in row:
                    if isinstance(val, (bool, np.bool_)):
                        return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def _cross2d(a: np.ndarray, b: np.ndarray) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def _point_in_ccw_convex_polygon(pt: np.ndarray, poly: np.ndarray, tol: float) -> bool:
    """Return True iff pt is inside or within tol of the boundary of CCW strictly convex poly."""
    h = poly.shape[0]
    v0 = poly[0]
    p_rel = pt - v0
    if float(np.hypot(p_rel[0], p_rel[1])) <= tol:
        return True

    e_first = poly[1] - v0
    l_first = float(np.hypot(e_first[0], e_first[1]))
    if _cross2d(e_first, p_rel) < -tol * max(l_first, 1.0):
        return False

    e_last = poly[h - 1] - v0
    l_last = float(np.hypot(e_last[0], e_last[1]))
    if _cross2d(e_last, p_rel) > tol * max(l_last, 1.0):
        return False

    # Binary search for wedge [v0, poly[lo], poly[lo+1]]
    lo = 1
    hi = h - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if _cross2d(poly[mid] - v0, p_rel) >= 0.0:
            lo = mid
        else:
            hi = mid

    edge = poly[lo + 1] - poly[lo]
    edge_len = float(np.hypot(edge[0], edge[1]))
    return _cross2d(edge, pt - poly[lo]) >= -tol * max(edge_len, 1.0)


def _is_cyclic_shift(a: list[int], b: list[int]) -> bool:
    if len(a) != len(b):
        return False
    if not a:
        return True
    try:
        start = b.index(a[0])
    except ValueError:
        return False
    return a == b[start:] + b[:start]


def is_solution(problem: Any, solution: Any) -> bool:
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
        if n < 3:
            return False

        hull_vertices = _parse_int_1d(solution["hull_vertices"])
        if hull_vertices is None:
            return False
        h = len(hull_vertices)
        if h < 3 or h > n:
            return False

        # Distinct valid indices in [0, n - 1]
        if any(idx < 0 or idx >= n for idx in hull_vertices):
            return False
        if len(set(hull_vertices)) != h:
            return False

        hull_points = _parse_real_2d(solution["hull_points"], 2)
        if hull_points is None or hull_points.shape != (h, 2):
            return False

        # hull_points must match points[hull_vertices]
        indexed_pts = points[hull_vertices]
        coord_scale = max(1.0, float(np.max(np.abs(points))))
        if not np.allclose(hull_points, indexed_pts, rtol=1e-6, atol=1e-8 * coord_scale):
            return False

        # Verify strict CCW convexity and winding number == 1 (no collinear boundary vertices, no star polygons)
        edge_vecs = np.roll(indexed_pts, -1, axis=0) - indexed_pts
        edge_lens = np.hypot(edge_vecs[:, 0], edge_vecs[:, 1])
        if np.any(edge_lens <= 1e-12 * coord_scale):
            return False

        next_vecs = np.roll(edge_vecs, -1, axis=0)
        next_lens = np.roll(edge_lens, -1)
        crosses = edge_vecs[:, 0] * next_vecs[:, 1] - edge_vecs[:, 1] * next_vecs[:, 0]
        dots = edge_vecs[:, 0] * next_vecs[:, 0] + edge_vecs[:, 1] * next_vecs[:, 1]
        sin_turns = crosses / (edge_lens * next_lens)

        # Every internal angle strictly < 180 degrees (strictly CCW)
        if np.any(sin_turns <= 1e-12):
            return False

        total_turn = float(np.sum(np.arctan2(crosses, dots)))
        if abs(total_turn - 2.0 * math.pi) > 1e-5:
            return False

        # Reference convex hull via scipy
        try:
            ref_hull = ConvexHull(points)
        except Exception:
            return False
        ref_verts = ref_hull.vertices.tolist()

        # Fast path: exact cyclic shift of reference hull vertices
        if _is_cyclic_shift(hull_vertices, ref_verts):
            return True

        # General path (handles duplicate coordinates at extreme points or near-collinear tolerance):
        # Since indexed_pts is a simple strictly convex CCW polygon whose vertices are a subset of points,
        # it equals conv(points) iff it contains all extreme vertices of ref_hull.
        tol = 1e-7 * coord_scale
        for v_idx in ref_verts:
            if not _point_in_ccw_convex_polygon(points[v_idx], indexed_pts, tol):
                return False

        return True
    except Exception:
        return False
