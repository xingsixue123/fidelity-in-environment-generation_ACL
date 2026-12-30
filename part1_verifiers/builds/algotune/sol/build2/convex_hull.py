import numpy as np
from scipy.spatial import ConvexHull

def is_solution(problem, solution) -> bool:
    try:
        pts=np.asarray(problem['points'],dtype=float)
        ids=np.asarray(solution['hull_vertices'])
        xy=np.asarray(solution['hull_points'],dtype=float)
        n=len(pts)
        if ids.ndim!=1 or ids.dtype.kind not in 'iu' or len(ids)<3 or len(set(ids.tolist()))!=len(ids) or np.any(ids<0) or np.any(ids>=n) or xy.shape!=(len(ids),2) or not np.all(np.isfinite(xy)):
            return False
        if not np.allclose(xy,pts[ids],atol=1e-9,rtol=0):
            return False
        expected=set(ConvexHull(pts).vertices.tolist())
        if set(ids.tolist()) != expected:
            return False
        edges=np.roll(xy,-1,axis=0)-xy
        area=np.sum(xy[:,0]*np.roll(xy[:,1],-1)-xy[:,1]*np.roll(xy[:,0],-1))
        cross=edges[:,0]*np.roll(edges[:,1],-1)-edges[:,1]*np.roll(edges[:,0],-1)
        return bool(area>0 and np.all(cross>1e-12))
    except Exception:
        return False
