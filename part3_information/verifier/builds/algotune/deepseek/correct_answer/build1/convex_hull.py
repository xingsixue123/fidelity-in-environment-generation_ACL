import numpy as np


def _cross(ax, ay, bx, by):
    return ax * by - ay * bx


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2 or len(pts) == 0:
            return False
        if not np.all(np.isfinite(pts)):
            return False
        if not isinstance(solution, dict):
            return False
        ivf = np.asarray(solution["hull_vertices"], dtype=float).ravel()
        hp = np.asarray(solution["hull_points"], dtype=float)
        if ivf.size == 0 or hp.ndim != 2 or hp.shape[1] != 2:
            return False
        if np.any(np.abs(ivf - np.round(ivf)) > 1e-9):
            return False
        iv = np.round(ivf).astype(int)
        if np.unique(iv).size != iv.size:
            return False
        if np.any(iv < 0) or np.any(iv >= len(pts)):
            return False
        if hp.shape != (iv.size, 2):
            return False
        span = float(np.max(np.ptp(pts, axis=0))) if len(pts) else 1.0
        scale = max(1.0, span)
        if not np.allclose(hp, pts[iv], rtol=0.0, atol=1e-9 * scale + 1e-12):
            return False
        if iv.size == 1:
            return np.allclose(pts, pts[0], rtol=0.0, atol=1e-10 * scale + 1e-12)
        if iv.size == 2:
            centered = pts - pts.mean(axis=0)
            axis = np.linalg.svd(centered, compute_uv=False)
            if len(pts) > 2 and axis[1] > 1e-7 * scale:
                return False
            direction = pts[iv[1]] - pts[iv[0]]
            norm = float(np.hypot(direction[0], direction[1]))
            if norm == 0.0:
                return False
            proj = centered @ (direction / norm)
            lo = int(np.argmin(proj))
            hi = int(np.argmax(proj))
            return set(iv.tolist()) == {lo, hi}
        poly = hp
        edges = np.roll(poly, -1, axis=0) - poly
        area2 = float(np.sum(poly[:, 0] * np.roll(poly[:, 1], -1)
                             - np.roll(poly[:, 0], -1) * poly[:, 1]))
        tol = 1e-8 * scale * scale
        if area2 <= tol:
            return False
        turns = _cross(edges[:, 0], edges[:, 1], np.roll(edges[:, 0], -1), np.roll(edges[:, 1], -1))
        if np.any(turns < -tol):
            return False
        for i in range(len(poly)):
            rel = pts - poly[i]
            side = _cross(edges[i, 0], edges[i, 1], rel[:, 0], rel[:, 1])
            if np.any(side < -tol):
                return False
        return True
    except Exception:
        return False
