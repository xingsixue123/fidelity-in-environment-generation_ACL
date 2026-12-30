import numpy as np
from scipy.spatial import ConvexHull

def _numeric_output(value, allow_none=False, allow_bool=False):
    if value is None: return allow_none
    if isinstance(value, (bool, np.bool_)): return allow_bool
    if isinstance(value, (int, float, complex, np.number)): return True
    if isinstance(value, np.ndarray):
        if value.dtype == object: return _numeric_output(value.tolist(), allow_none, allow_bool)
        return np.issubdtype(value.dtype, np.number)
    if isinstance(value, dict): return all(_numeric_output(x, allow_none, allow_bool) for x in value.values())
    if isinstance(value, (list, tuple)): return all(_numeric_output(x, allow_none, allow_bool) for x in value)
    return False

def is_solution(problem, solution) -> bool:
    try:
        if not _numeric_output(solution): return False
        points=np.asarray(problem['points'],dtype=float); idx=solution['hull_vertices']; P=np.asarray(solution['hull_points'],dtype=float)
        n=len(points);m=len(idx)
        if m<3 or P.shape!=(m,2) or not np.isfinite(P).all():return False
        ids=[]
        for x in idx:
            if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,np.integer)) or not 0<=int(x)<n:return False
            ids.append(int(x))
        if len(set(ids))!=m or not np.allclose(P,points[ids],atol=1e-8,rtol=0):return False
        hull=ConvexHull(points); wanted=points[hull.vertices]
        if m!=len(wanted):return False
        for p in wanted:
            if np.min(np.linalg.norm(P-p,axis=1))>1e-7:return False
        cross=np.sum(P[:,0]*np.roll(P[:,1],-1)-P[:,1]*np.roll(P[:,0],-1))
        if cross<=0:return False
        turns=np.cross(np.roll(P,-1,axis=0)-P,np.roll(P,-2,axis=0)-np.roll(P,-1,axis=0))
        return bool(np.all(turns>1e-10))
    except BaseException:return False
