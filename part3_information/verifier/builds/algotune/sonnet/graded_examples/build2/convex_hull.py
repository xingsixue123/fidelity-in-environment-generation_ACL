import numpy as np


def _as_int_array(v):
    """Return a 1-D int64 array from a list / tuple / ndarray of integers (not bools, not floats)."""
    if isinstance(v, np.ndarray):
        if v.ndim != 1 or v.dtype.kind not in "iu":
            raise ValueError("bad vertex array")
        return v.astype(np.int64)
    if not isinstance(v, (list, tuple)):
        raise ValueError("bad vertex container")
    out = []
    for x in v:
        if isinstance(x, (bool, np.bool_)):
            raise ValueError("bool index")
        if isinstance(x, (int, np.integer)):
            out.append(int(x))
        else:
            raise ValueError("non integer index")
    return np.array(out, dtype=np.int64)


def _all_points_inside(V, P, tol):
    """V: (k,2) strictly convex ccw polygon, k>=3.  P: (N,2).  True iff every point is inside
    (or within `tol` of) the polygon.  O(N log k) using a fan triangulation from V[0]."""
    k = V.shape[0]
    v0 = V[0]
    R = V[1:] - v0  # rays to the other vertices (k-1,2)
    r1 = R[0]

    def ang(w):
        cr = r1[0] * w[:, 1] - r1[1] * w[:, 0]
        dt = r1[0] * w[:, 0] + r1[1] * w[:, 1]
        return np.arctan2(cr, dt)

    a = ang(R)  # increasing from 0 for a convex ccw polygon
    a = np.maximum.accumulate(a)
    W = P - v0
    ap = ang(W)
    # wedge index w in 1..k-2 : triangle (v0, V[w], V[w+1])
    w = np.searchsorted(a, ap, side="right")  # a[0]=0 -> index of first ray with angle > ap (1-based ray idx = pos)
    w = np.clip(w, 1, k - 2)

    ok = np.zeros(P.shape[0], dtype=bool)
    for dw in (-1, 0, 1):
        ww = np.clip(w + dw, 1, k - 2)
        A = np.broadcast_to(v0, P.shape)
        B = V[ww]
        C = V[ww + 1]
        good = np.ones(P.shape[0], dtype=bool)
        for (S, T) in ((A, B), (B, C), (C, A)):
            e = T - S
            L = np.sqrt(e[:, 0] ** 2 + e[:, 1] ** 2)
            cr = e[:, 0] * (P[:, 1] - S[:, 1]) - e[:, 1] * (P[:, 0] - S[:, 0])
            good &= cr >= -tol * np.maximum(L, 1e-300)
        ok |= good
    return bool(ok.all())


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        P = np.asarray(problem["points"], dtype=float)
        if P.ndim != 2 or P.shape[1] != 2 or not np.all(np.isfinite(P)):
            return False
        N = P.shape[0]

        hv = _as_int_array(solution["hull_vertices"])
        k = hv.size
        if k < 3:
            return False
        if hv.min() < 0 or hv.max() >= N:
            return False
        if np.unique(hv).size != k:
            return False

        hp = solution["hull_points"]
        hp = np.asarray(hp, dtype=float)
        if hp.shape != (k, 2) or not np.all(np.isfinite(hp)):
            return False

        V = P[hv]
        scale = max(1.0, float(np.max(np.abs(P))))
        if not np.allclose(hp, V, rtol=1e-9, atol=1e-9 * scale):
            return False

        # ---- strictly convex, counter-clockwise, simple (turning number 1)
        e1 = np.roll(V, -1, axis=0) - V
        e2 = np.roll(e1, -1, axis=0)
        n1 = np.hypot(e1[:, 0], e1[:, 1])
        n2 = np.hypot(e2[:, 0], e2[:, 1])
        if np.any(n1 <= 0):
            return False
        cr = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        dt = e1[:, 0] * e2[:, 0] + e1[:, 1] * e2[:, 1]
        sin_turn = cr / (n1 * n2)
        if np.any(sin_turn <= 1e-10):
            return False
        total = float(np.sum(np.arctan2(cr, dt)))
        if abs(total - 2.0 * np.pi) > 1e-6:
            return False
        area2 = float(np.sum(V[:, 0] * np.roll(V[:, 1], -1) - np.roll(V[:, 0], -1) * V[:, 1]))
        if area2 <= 0:
            return False

        # ---- every input point lies inside the polygon (or on its boundary)
        tol = 1e-9 * scale
        if not _all_points_inside(V, P, tol):
            return False
        return True
    except Exception:
        return False
