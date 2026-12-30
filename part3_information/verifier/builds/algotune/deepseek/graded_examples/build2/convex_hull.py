import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem['points'], dtype=float)
        if P.ndim != 2 or P.shape[1] != 2 or P.shape[0] == 0:
            return False
        n = P.shape[0]
        if not isinstance(solution, dict):
            return False
        hv = solution.get('hull_vertices')
        hp = np.asarray(solution.get('hull_points'), dtype=float)
        if not isinstance(hv, (list, tuple, np.ndarray)):
            return False
        h = len(hv)
        if hp.shape != (h, 2) or h == 0 or h > n:
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(hp))):
            return False

        verts = []
        for v in hv:
            if isinstance(v, (bool, np.bool_)):
                return False
            iv = int(v)
            if iv != v or iv < 0 or iv >= n:
                return False
            verts.append(iv)
        if len(set(verts)) != h:
            return False

        scale = max(1.0, float(np.max(np.abs(P))))
        tol = 1e-9 * scale
        if not np.allclose(hp, P[verts], rtol=0.0, atol=tol):
            return False

        if h == 1:
            return bool(np.max(np.linalg.norm(P - P[verts[0]], axis=1)) <= tol)
        if h == 2:
            a, b = P[verts[0]], P[verts[1]]
            e = b - a
            cross = e[0] * (P[:, 1] - a[1]) - e[1] * (P[:, 0] - a[0])
            if np.max(np.abs(cross)) > tol * scale:
                return False
            dot = (P - a) @ e
            return bool(np.min(dot) >= -tol * scale and np.max(dot) <= np.dot(e, e) + tol * scale)

        Q = hp
        # Strictly convex and counter-clockwise.
        e = np.roll(Q, -1, axis=0) - Q
        cross = e[:, 0] * np.roll(e[:, 1], -1) - e[:, 1] * np.roll(e[:, 0], -1)
        if np.any(cross <= 1e-12 * scale * scale):
            return False

        # Every original point is on or inside every oriented edge.
        for i in range(h):
            a = Q[i]
            d = Q[(i + 1) % h] - a
            vals = d[0] * (P[:, 1] - a[1]) - d[1] * (P[:, 0] - a[0])
            if np.min(vals) < -1e-8 * scale * scale:
                return False
        return True
    except Exception:
        return False
