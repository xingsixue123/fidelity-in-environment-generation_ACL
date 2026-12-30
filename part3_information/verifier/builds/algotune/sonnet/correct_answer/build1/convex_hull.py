"""Validator for convex_hull.

Accepts a dict with "hull_vertices" (indices into problem["points"]) and "hull_points" (the coordinates of
those points) describing a strictly convex polygon in counter-clockwise order that contains every input point.
Checked geometrically (not by comparing with Qhull), so any starting vertex is fine.
"""
import numpy as np

_EPS_IN = 1e-9      # a point may lie at most this far (absolute) outside a hull edge
_EPS_POINTS = 1e-9  # hull_points must equal points[hull_vertices] up to this
_MIN_SIN = 1e-10    # |sin(turn angle)| must exceed this at every vertex (interior angle < 180 deg)


def _indices(x):
    a = np.asarray(x)
    if a.ndim != 1:
        raise ValueError("not 1-d")
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        r = np.rint(a)
        if not np.all(np.isfinite(a)) or np.any(r != a):
            raise ValueError("non integral")
        return r.astype(np.int64)
    raise ValueError("bad dtype")


def _is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        P = np.asarray(problem["points"], dtype=float)
        if P.ndim != 2 or P.shape[1] != 2 or len(P) < 3 or not np.all(np.isfinite(P)):
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        hv = _indices(solution["hull_vertices"])
        hp_raw = np.asarray(solution["hull_points"])
        if hp_raw.dtype.kind not in "biuf":
            return False
        hp = hp_raw.astype(float)
        h = len(hv)
        if h < 3 or hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
            return False
        if hv.min() < 0 or hv.max() >= len(P) or len(np.unique(hv)) != h:
            return False
        V = P[hv]
        if np.max(np.abs(V - hp)) > _EPS_POINTS:
            return False

        # --- polygon must be a strictly convex, counter-clockwise, simple polygon ---
        E = np.roll(V, -1, axis=0) - V                    # edge i : V[i] -> V[i+1]
        L = np.hypot(E[:, 0], E[:, 1])
        if np.any(L <= 0):
            return False
        E2 = np.roll(E, -1, axis=0)                       # edge i+1
        cross = E[:, 0] * E2[:, 1] - E[:, 1] * E2[:, 0]
        dot = E[:, 0] * E2[:, 0] + E[:, 1] * E2[:, 1]
        L2 = np.roll(L, -1)
        if np.any(cross / (L * L2) <= _MIN_SIN):
            return False
        turning = np.sum(np.arctan2(cross, dot))          # = 2*pi for a convex CCW simple polygon
        if abs(turning - 2 * np.pi) > 1e-6:
            return False

        # --- every input point is inside (or on the boundary of) the polygon ---
        c = V.mean(axis=0)
        ang_v = np.arctan2(V[:, 1] - c[1], V[:, 0] - c[0])
        start = int(np.argmin(ang_v))
        order = (np.arange(h) + start) % h
        Vo = V[order]
        ang_o = ang_v[order]
        if np.any(np.diff(ang_o) <= 0):
            return False
        d = P - c
        ang_p = np.arctan2(d[:, 1], d[:, 0])
        # wedge index: wedge i spans [ang_o[i], ang_o[i+1]) ; the last wedge wraps around
        w = np.searchsorted(ang_o, ang_p, side="right") - 1
        w[w < 0] = h - 1
        A = Vo[w]
        B = Vo[(w + 1) % h]
        e = B - A
        el = np.hypot(e[:, 0], e[:, 1])
        cr = e[:, 0] * (P[:, 1] - A[:, 1]) - e[:, 1] * (P[:, 0] - A[:, 0])
        if np.any(cr < -_EPS_IN * el):
            return False
        return True
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
