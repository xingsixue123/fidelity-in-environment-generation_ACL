import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix

def is_solution(problem, solution) -> bool:
    try:
        fixed=np.asarray(problem['fixed_costs'],dtype=float)
        capacity=np.asarray(problem['capacities'],dtype=float)
        demand=np.asarray(problem['demands'],dtype=float)
        transport=np.asarray(problem['transportation_costs'],dtype=float)
        f=len(fixed); c=len(demand)
        raw_y=np.asarray(solution['facility_status'])
        x=np.asarray(solution['assignments'],dtype=float)
        value=float(solution['objective_value'])
        if raw_y.shape!=(f,) or x.shape!=(f,c) or not np.all(np.isfinite(x)) or not np.isfinite(value):
            return False
        if raw_y.dtype.kind == 'b':
            y=raw_y.astype(float)
        elif raw_y.dtype.kind in 'iuf' and np.all(np.isfinite(raw_y)) and np.all((raw_y==0)|(raw_y==1)):
            y=raw_y.astype(float)
        else:
            return False
        if np.max(np.abs(x-np.round(x)))>1e-7 or np.any(x < -1e-7) or np.any(x > 1+1e-7) or np.any(x>y[:,None]+1e-7):
            return False
        x=np.round(x)
        if not np.all(x.sum(axis=0)==1) or np.any(x@demand > capacity*y+1e-6):
            return False
        actual=float(fixed@y+np.sum(transport*x))
        if abs(value-actual)>1e-7*max(1.,abs(actual)):
            return False
        # x variables first, then facility indicators.
        count=f*c+f
        M=lil_matrix((c+f+f*c,count),dtype=float)
        lo=np.full(c+f+f*c,-np.inf); hi=np.zeros_like(lo)
        for j in range(c):
            for i in range(f): M[j,i*c+j]=1
            lo[j]=hi[j]=1
        for i in range(f):
            for j in range(c):
                M[c+i,i*c+j]=demand[j]
                M[c+f+i*c+j,i*c+j]=1
                M[c+f+i*c+j,f*c+i]=-1
            M[c+i,f*c+i]=-capacity[i]
        result=milp(np.r_[transport.ravel(),fixed],integrality=np.ones(count),bounds=Bounds(0,1),constraints=LinearConstraint(M.tocsr(),lo,hi),options={'mip_rel_gap':1e-8})
        return bool(result.success and actual <= result.fun+1e-7*max(1.,abs(result.fun)))
    except Exception:
        return False
