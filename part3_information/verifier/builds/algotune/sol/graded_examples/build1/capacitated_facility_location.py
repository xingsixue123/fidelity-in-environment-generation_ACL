
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix
def _check(problem,solution):
    if not isinstance(solution,dict): return False
    fc=np.asarray(problem['fixed_costs'],dtype=float); cap=np.asarray(problem['capacities'],dtype=float)
    dem=np.asarray(problem['demands'],dtype=float); tc=np.asarray(problem['transportation_costs'],dtype=float)
    f=len(fc); m=len(dem); raw=np.asarray(solution['facility_status'])
    if raw.shape!=(f,) or any(v not in (True,False,0,1) for v in raw): return False
    y=raw.astype(float); x=np.asarray(solution['assignments'],dtype=float); claimed=float(solution['objective_value'])
    if x.shape!=(f,m) or not np.isfinite(x).all() or not np.isfinite(claimed): return False
    if not np.allclose(x,np.round(x),atol=1e-7) or np.any(x< -1e-7) or np.any(x>1+1e-7): return False
    if not np.allclose(x.sum(axis=0),1,atol=1e-7) or np.any(x>y[:,None]+1e-7) or np.any(x@dem>cap*y+1e-6): return False
    cost=fc@y+np.sum(tc*x)
    if abs(cost-claimed)>1e-6*max(1.,abs(cost)): return False
    size=f+f*m; c=np.r_[fc,tc.ravel()]; mat=lil_matrix((m+f+f*m,size))
    lo=np.full(m+f+f*m,-np.inf); hi=np.zeros(m+f+f*m)
    for j in range(m):
        mat[j,f+np.arange(f)*m+j]=1; lo[j]=hi[j]=1
    for i in range(f):
        mat[m+i,i]=-cap[i]; mat[m+i,f+i*m:f+(i+1)*m]=dem
        for j in range(m):
            row=m+f+i*m+j; mat[row,i]=-1; mat[row,f+i*m+j]=1
    result=milp(c,integrality=np.ones(size),bounds=Bounds(0,1),constraints=LinearConstraint(mat.tocsr(),lo,hi),options={'mip_rel_gap':1e-8})
    return bool(result.success and cost<=result.fun+1e-5*max(1.,abs(result.fun)))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
