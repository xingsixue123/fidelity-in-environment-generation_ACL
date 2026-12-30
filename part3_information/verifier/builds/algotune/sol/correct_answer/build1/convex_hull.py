import numpy as np
from scipy.spatial import ConvexHull

def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        raw = np.asarray(solution['hull_vertices'])
        if raw.ndim != 1 or raw.dtype.kind not in 'iu' or len(raw) < 3:
            return False
        ids = raw.astype(int)
        if np.any(ids < 0) or np.any(ids >= len(points)) or len(set(ids.tolist())) != len(ids):
            return False
        hp = np.asarray(solution['hull_points'], dtype=float)
        if hp.shape != (len(ids),2) or not np.all(np.isfinite(hp)) or not np.allclose(hp, points[ids],atol=1e-7,rtol=0):
            return False
        expected = ConvexHull(points).vertices.tolist()
        if set(ids.tolist()) != set(expected):
            return False
        area = np.sum(hp[:,0]*np.roll(hp[:,1],-1)-hp[:,1]*np.roll(hp[:,0],-1))
        return area > 0 and any(ids.tolist() == expected[i:]+expected[:i] for i in range(len(ids)))
    except Exception:
        return False
