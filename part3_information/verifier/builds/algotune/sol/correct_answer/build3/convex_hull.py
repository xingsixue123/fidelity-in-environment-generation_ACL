import numpy as np
from scipy.spatial import ConvexHull

def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict): return False
        p = np.asarray(problem['points'], dtype=float)
        h = np.asarray(solution['hull_vertices'])
        q = np.asarray(solution['hull_points'], dtype=float)
        if p.ndim != 2 or p.shape[1] != 2 or h.ndim != 1 or len(h) < 3 or q.shape != (len(h), 2): return False
        if h.dtype.kind not in 'iu' or np.any(h < 0) or np.any(h >= len(p)) or len(set(h.tolist())) != len(h) or not np.all(np.isfinite(q)): return False
        if not np.allclose(q, p[h], rtol=1e-9, atol=1e-10): return False
        ref = ConvexHull(p).vertices
        if len(h) != len(ref) or set(h.tolist()) != set(ref.tolist()): return False
        return any(np.array_equal(h, np.roll(ref, i)) for i in range(len(ref)))
    except Exception: return False
