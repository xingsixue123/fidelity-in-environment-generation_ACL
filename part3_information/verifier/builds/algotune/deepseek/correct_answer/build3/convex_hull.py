import numpy as np
from scipy.spatial import ConvexHull


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        pts = np.asarray(problem['points'], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] == 0:
            return False
        if not np.all(np.isfinite(pts)):
            return False
        hv_raw = solution['hull_vertices']
        hp_raw = solution['hull_points']
        if not isinstance(hv_raw, (list, tuple, np.ndarray)):
            return False
        hv = np.asarray(hv_raw)
        if hv.ndim != 1 or hv.size == 0:
            return False
        if hv.dtype == bool or not np.all(np.isfinite(hv.astype(float))):
            return False
        hvi = hv.astype(np.int64)
        if np.max(np.abs(hv.astype(float) - hvi)) > 1e-9:
            return False
        if np.any(hvi < 0) or np.any(hvi >= len(pts)):
            return False
        if len(set(hvi.tolist())) != hvi.size:
            return False
        hp = np.asarray(hp_raw, dtype=float)
        if hp.shape != (hvi.size, 2) or not np.all(np.isfinite(hp)):
            return False
        if np.max(np.abs(hp - pts[hvi])) > 1e-6 * (1.0 + np.max(np.abs(pts))):
            return False

        # Reference extreme vertices.  Handle degenerate (collinear) point sets.
        try:
            ref = ConvexHull(pts).vertices
            return _check_polygon(pts, hvi, set(ref.tolist()))
        except Exception:
            # Degenerate hull: find the two most distant points and check all are on that segment.
            dif = pts[:, None, :] - pts[None, :, :]
            d2 = np.sum(dif * dif, axis=2)
            i, j = np.unravel_index(np.argmax(d2), d2.shape)
            if d2[i, j] <= 1e-18:
                # all points coincide
                return set(hvi.tolist()) == {int(i)} and len(hvi) == 1
            if set(hvi.tolist()) != {int(i), int(j)} or len(hvi) != 2:
                return False
            a, b = pts[i], pts[j]
            ab = b - a
            denom = float(ab @ ab)
            for p in pts:
                t = float((p - a) @ ab) / denom
                if t < -1e-9 or t > 1.0 + 1e-9:
                    return False
                proj = a + t * ab
                if np.linalg.norm(p - proj) > 1e-6 * (1.0 + np.linalg.norm(ab)):
                    return False
            return True
    except Exception:
        return False


def _check_polygon(pts, hvi, ref_set):
    if set(hvi.tolist()) != ref_set:
        return False
    hp = pts[hvi]
    n = len(hvi)
    if n < 3:
        return False
    # counter-clockwise, strictly convex (no three consecutive collinear vertices)
    area2 = 0.0
    for k in range(n):
        x1, y1 = hp[k]
        x2, y2 = hp[(k + 1) % n]
        area2 += x1 * y2 - x2 * y1
    scale = 1.0 + float(np.max(np.abs(hp)))
    tol = 1e-12 * scale * scale
    if area2 <= tol:
        return False
    for k in range(n):
        c = _cross(hp[k], hp[(k + 1) % n], hp[(k + 2) % n])
        if c <= tol:
            return False
    # All points inside or on boundary (guaranteed by set equality, checked again cheaply).
    for p in pts:
        for k in range(n):
            if _cross(hp[k], hp[(k + 1) % n], p) < -tol:
                return False
    return True
