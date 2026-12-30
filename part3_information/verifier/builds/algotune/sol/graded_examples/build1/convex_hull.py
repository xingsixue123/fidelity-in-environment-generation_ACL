
import numpy as np
from scipy.spatial import ConvexHull
def _check(problem, solution):
    if not isinstance(solution,dict): return False
    p=np.asarray(problem['points'],dtype=float); h=solution.get('hull_vertices'); q=np.asarray(solution.get('hull_points'),dtype=float)
    if not isinstance(h,(list,tuple,np.ndarray)) or len(h)<3: return False
    if any(isinstance(i,(bool,np.bool_)) or not isinstance(i,(int,np.integer)) or i<0 or i>=len(p) for i in h): return False
    if len(set(h))!=len(h) or q.shape!=(len(h),2) or not np.isfinite(q).all(): return False
    if not np.allclose(q,p[h],rtol=0,atol=1e-9): return False
    e=np.roll(q,-1,axis=0)-q
    turns=e[:,0]*np.roll(e,-1,axis=0)[:,1]-e[:,1]*np.roll(e,-1,axis=0)[:,0]
    if np.any(turns<=1e-12): return False
    ref=set(ConvexHull(p).vertices)
    return set(h)==ref

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
