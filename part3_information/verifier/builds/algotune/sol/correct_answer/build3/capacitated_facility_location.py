import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix

def is_solution(problem, solution) -> bool:
    try:
        fixed=np.asarray(problem['fixed_costs'],dtype=float); cap=np.asarray(problem['capacities'],dtype=float)
        demand=np.asarray(problem['demands'],dtype=float); cost=np.asarray(problem['transportation_costs'],dtype=float)
        nf=len(fixed); nc=len(demand)
        if not isinstance(solution,dict): return False
        y=np.asarray(solution['facility_status']); x=np.asarray(solution['assignments'],dtype=float); objective=float(solution['objective_value'])
        if y.shape!=(nf,) or x.shape!=(nf,nc) or cost.shape!=(nf,nc) or not (np.all(np.isfinite(x)) and np.isfinite(objective)): return False
        if y.dtype.kind=='b': yy=y.astype(int)
        elif y.dtype.kind in 'iu' and np.all((y==0)|(y==1)): yy=y.astype(int)
        else: return False
        if np.any(np.abs(x-np.round(x))>1e-7) or np.any((x < -1e-7)|(x>1+1e-7)): return False
        xx=np.round(x).astype(int)
        if np.any(xx.sum(axis=0)!=1) or np.any(xx>yy[:,None]) or np.any(xx@demand>cap*yy+1e-7): return False
        got=fixed@yy+np.sum(cost*xx)
        if abs(objective-got)>1e-5*max(1.,abs(got)): return False
        # Independent mixed-integer optimum: variables are open flags followed by assignments.
        nv=nf+nf*nc; rows=nc+nf; mat=lil_matrix((rows,nv),dtype=float)
        for j in range(nc):
            for i in range(nf): mat[j,nf+i*nc+j]=1
        for i in range(nf):
            mat[nc+i,i]=-cap[i]
            for j in range(nc): mat[nc+i,nf+i*nc+j]=demand[j]
        lower=np.r_[np.ones(nc),np.full(nf,-np.inf)]; upper=np.r_[np.ones(nc),np.zeros(nf)]
        res=milp(np.r_[fixed,cost.ravel()],integrality=np.ones(nv),bounds=Bounds(np.zeros(nv),np.ones(nv)),constraints=LinearConstraint(mat.tocsr(),lower,upper),options={'mip_rel_gap':1e-8})
        return bool(res.success and got<=res.fun+1e-5*max(1.,abs(res.fun)))
    except Exception: return False
