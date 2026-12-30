import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2:
            return False
        if not np.all(np.isfinite(pts)):
            return False
        n = pts.shape[0]
        if not isinstance(solution, dict):
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        hv = solution["hull_vertices"]
        hp = solution["hull_points"]
        if not isinstance(hv, (list, tuple)) or not isinstance(hp, (list, tuple)):
            return False
        if len(hv) != len(hp):
            return False
        if len(hv) == 0:
            return n == 0
        indices = []
        for v in hv:
            if isinstance(v, (bool, np.bool_)):
                return False
            iv = int(v)
            if iv != v or iv < 0 or iv >= n:
                return False
            indices.append(iv)
        if len(set(indices)) != len(indices):
            return False
        H = np.asarray(hp, dtype=float)
        if H.shape != (len(indices), 2) or not np.all(np.isfinite(H)):
            return False
        V = pts[indices]
        if np.max(np.abs(H - V)) > 1e-8:
            return False

        # Degenerate cases: fewer than three points cannot form a polygon.
        if len(indices) < 3:
            return len(indices) == n and n < 3

        # Strictly convex, counter-clockwise polygon.
        m = len(indices)
        crosses = []
        for i in range(m):
            a = V[i]
            b = V[(i + 1) % m]
            c = V[(i + 2) % m]
            crosses.append(float(np.cross(b - a, c - b)))
        crosses = np.asarray(crosses)
        area_scale = max(1.0, float(np.max(np.abs(V))) ** 2)
        if np.min(crosses) <= 1e-12 * area_scale:
            return False

        # Every given point must be inside or on the boundary.
        tol = 1e-9 * area_scale
        for i in range(m):
            a = V[i]
            b = V[(i + 1) % m]
            edge = b - a
            # CCW polygon: all points satisfy cross(edge, p-a) >= 0.
            d = edge[0] * (pts[:, 1] - a[1]) - edge[1] * (pts[:, 0] - a[0])
            if np.min(d) < -tol:
                return False
        return True
    except Exception:
        return False
