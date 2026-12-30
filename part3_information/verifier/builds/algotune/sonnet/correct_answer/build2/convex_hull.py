import numpy as np


def _int_vec(x):
    if x is None or isinstance(x, (str, bytes, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.ndim != 1 or a.size == 0:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f" and np.all(np.isfinite(a)) and np.all(a == np.round(a)):
        return a.astype(np.int64)
    return None


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=np.float64)
        if P.ndim != 2 or P.shape[1] != 2 or not np.all(np.isfinite(P)):
            return False
        N = P.shape[0]
        if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        idx = _int_vec(solution["hull_vertices"])
        hp = solution["hull_points"]
        if idx is None or hp is None or isinstance(hp, (str, bytes, dict)):
            return False
        hp = np.asarray(hp)
        if hp.dtype.kind not in "iuf":
            return False
        hp = hp.astype(np.float64)
        h = len(idx)
        if h < 3 or hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
            return False
        if idx.min() < 0 or idx.max() >= N or len(np.unique(idx)) != h:
            return False
        extent = float(np.max(P.max(axis=0) - P.min(axis=0)))
        if extent <= 0:
            return False
        eps = 1e-9 * extent
        # hull_points are the coordinates of the listed vertices
        H = P[idx]
        if np.max(np.abs(hp - H)) > 1e-9 * max(1.0, float(np.max(np.abs(P)))):
            return False
        # edges a_i -> a_{i+1}
        nxt = np.roll(H, -1, axis=0)
        e = nxt - H
        elen = np.hypot(e[:, 0], e[:, 1])
        if np.any(elen <= 0):
            return False
        # counter-clockwise: positive signed area
        area2 = float(np.sum(H[:, 0] * nxt[:, 1] - nxt[:, 0] * H[:, 1]))
        if area2 <= 0:
            return False
        # every vertex is a strict left turn (interior angle < 180 deg): the vertex must lie
        # strictly off the segment joining its neighbours
        prv = np.roll(H, 1, axis=0)
        cr = (H[:, 0] - prv[:, 0]) * (nxt[:, 1] - H[:, 1]) - (H[:, 1] - prv[:, 1]) * (nxt[:, 0] - H[:, 0])
        chord = np.hypot(nxt[:, 0] - prv[:, 0], nxt[:, 1] - prv[:, 1])
        dist_to_chord = cr / np.maximum(chord, 1e-300)
        if np.any(dist_to_chord <= eps):
            return False
        # all input points lie inside / on the boundary of the polygon: left of (or on) every edge
        nx_, ny_ = -e[:, 1] / elen, e[:, 0] / elen   # inward unit normals of CCW edges
        c_ = nx_ * H[:, 0] + ny_ * H[:, 1]
        chunk = max(1, int(4_000_000 // max(h, 1)))
        for s in range(0, N, chunk):
            Q = P[s:s + chunk]
            sd = Q[:, 0:1] * nx_[None, :] + Q[:, 1:2] * ny_[None, :] - c_[None, :]
            if np.min(sd) < -eps:
                return False
        return True
    except Exception:
        return False
