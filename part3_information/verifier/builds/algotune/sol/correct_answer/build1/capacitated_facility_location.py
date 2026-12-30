import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix

def is_solution(problem, solution) -> bool:
    try:
        fixed=np.asarray(problem['fixed_costs'],dtype=float)
        cap=np.asarray(problem['capacities'],dtype=float)
        demand=np.asarray(problem['demands'],dtype=float)
        costs=np.asarray(problem['transportation_costs'],dtype=float)
        n=len(fixed); m=len(demand)
        y=np.asarray(solution['facility_status'],dtype=float)
        x=np.asarray(solution['assignments'],dtype=float)
        reported=float(solution['objective_value'])
        if y.shape!=(n,) or x.shape!=(n,m) or not np.all(np.isfinite(y)) or not np.all(np.isfinite(x)) or not np.isfinite(reported):
            return False
        if not np.all((abs(y)<1e-7)|(abs(y-1)<1e-7)) or not np.all((abs(x)<1e-7)|(abs(x-1)<1e-7)):
            return False
        if not np.allclose(x.sum(axis=0),1,atol=1e-7,rtol=0) or np.any(x>y[:,None]+1e-7) or np.any(x@demand>cap*y+1e-6):
            return False
        achieved=float(fixed@y+np.sum(costs*x))
        if abs(reported-achieved)>1e-7*max(1,abs(achieved)):
            return False
        # Binary MILP: variables y_i followed by x_ij.
        c=np.concatenate((fixed,costs.ravel()))
        rows=m+n+n*m
        mat=lil_matrix((rows,len(c)),dtype=float)
        low=np.full(rows,-np.inf); high=np.zeros(rows)
        for j in range(m):
            for i in range(n): mat[j,n+i*m+j]=1
            low[j]=high[j]=1
        for i in range(n):
            mat[m+i,i]=-cap[i]
            for j in range(m):
                idx=n+i*m+j
                mat[m+i,idx]=demand[j]
                row=m+n+i*m+j
                mat[row,idx]=1; mat[row,i]=-1
        result=milp(c,integrality=np.ones(len(c)),bounds=Bounds(0,1),constraints=LinearConstraint(mat.tocsr(),low,high),options={'mip_rel_gap':1e-8})
        return result.success and achieved <= result.fun+1e-7*max(1,abs(result.fun))
    except Exception:
        return False
