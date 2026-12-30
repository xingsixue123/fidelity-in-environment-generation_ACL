"""Validator for convex_hull.

hull_vertices: indices of the hull vertices in counter-clockwise order (each index once, no repeat of the first one at
the end); hull_points: the coordinates of those vertices (must equal points[hull_vertices]).
Accepted iff the polygon is a strictly convex, counter-clockwise simple polygon (every turn is a proper left turn: no
vertex lies on the segment between its neighbours, i.e. all interior angles < 180 degrees) that contains every input
point (up to a distance of 1e-10 * extent). Any rotation of the cyclic order is accepted.
"""
import numpy as np


def _index_array(x):
    a = np.asarray(x)
    if a.ndim != 1 or a.dtype.kind not in 'iu':
        raise ValueError('bad indices')
    return a.astype(np.int64)


def is_solution(problem, solution):
    try:
        pts = np.asarray(problem['points'], dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3 or not np.all(np.isfinite(pts)):
            return False
        N = pts.shape[0]
        if not isinstance(solution, dict) or 'hull_vertices' not in solution or 'hull_points' not in solution:
            return False
        hv = _index_array(solution['hull_vertices'])
        hp = np.asarray(solution['hull_points'])
        if hp.dtype.kind not in 'fiu':
            return False
        hp = hp.astype(np.float64)
        H = hv.shape[0]
        if H < 3 or hp.shape != (H, 2) or not np.all(np.isfinite(hp)):
            return False
        if hv.min() < 0 or hv.max() >= N or np.unique(hv).shape[0] != H:
            return False
        V = pts[hv]
        extent = float(np.max(pts.max(axis=0) - pts.min(axis=0)))
        if extent <= 0:
            return False
        if np.max(np.abs(hp - V)) > 1e-9 * max(extent, np.max(np.abs(pts))):
            return False
        dtol = 1e-10 * extent  # allowed distance outside an edge (round-off)
        stol = 1e-12 * extent  # a vertex must stick out of the chord of its neighbours by more than this

        E = np.roll(V, -1, axis=0) - V           # edge i: V[i] -> V[i+1]
        elen = np.hypot(E[:, 0], E[:, 1])
        if np.any(elen <= 0):
            return False
        # counter-clockwise, strictly convex at every vertex
        Eprev = np.roll(E, 1, axis=0)            # edge V[i-1] -> V[i]
        cross = Eprev[:, 0] * E[:, 1] - Eprev[:, 1] * E[:, 0]
        chord = np.hypot(Eprev[:, 0] + E[:, 0], Eprev[:, 1] + E[:, 1])  # |V[i+1] - V[i-1]|
        if np.any(chord <= 0):
            return False
        if np.any(cross / chord <= stol):
            return False
        # total turning must be exactly one revolution (excludes star polygons / multiple windings)
        dot = Eprev[:, 0] * E[:, 0] + Eprev[:, 1] * E[:, 1]
        turn = np.arctan2(cross, dot).sum()
        if abs(turn - 2 * np.pi) > 1e-6:
            return False
        # containment of all points: locate each point's angular sector around an interior point
        c = V.mean(axis=0)
        ang = np.arctan2(V[:, 1] - c[1], V[:, 0] - c[0])
        k = int(np.argmin(ang))
        order = (np.arange(H) + k) % H
        Vo = V[order]
        ango = ang[order]
        if np.any(np.diff(ango) <= 0):
            return False
        Eo = np.roll(Vo, -1, axis=0) - Vo
        eo = np.hypot(Eo[:, 0], Eo[:, 1])
        phi = np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0])
        j = np.searchsorted(ango, phi, side='right') - 1
        j = np.where(j < 0, H - 1, j)           # angles below the smallest vertex angle lie in the wrap-around sector
        for shift in (0, -1, 1):                 # also test neighbouring edges (angle round-off at sector borders)
            jj = (j + shift) % H
            dx = pts[:, 0] - Vo[jj, 0]
            dy = pts[:, 1] - Vo[jj, 1]
            sd = (Eo[jj, 0] * dy - Eo[jj, 1] * dx) / eo[jj]   # signed distance, > 0 inside (left of the edge)
            if np.any(sd < -dtol):
                return False
        return True
    except Exception:
        return False
