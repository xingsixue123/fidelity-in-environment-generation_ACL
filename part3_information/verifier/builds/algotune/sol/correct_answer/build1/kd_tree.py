import numpy as np
from scipy.spatial import cKDTree

def is_solution(problem, solution) -> bool:
    try:
        points=np.asarray(problem['points'],dtype=float)
        queries=np.asarray(problem['queries'],dtype=float)
        k=min(int(problem['k']),len(points))
        tree=cKDTree(points)
        def check(ids_data, dist_data, q):
            ids=np.asarray(ids_data)
            ds=np.asarray(dist_data,dtype=float)
            if ids.shape!=(len(q),k) or ds.shape!=(len(q),k) or ids.dtype.kind not in 'iu' or not np.all(np.isfinite(ds)):
                return False
            if np.any(ids<0) or np.any(ids>=len(points)) or np.any(np.diff(ds,axis=1)<-2e-5):
                return False
            if any(len(set(row.tolist()))!=k for row in ids):
                return False
            actual=np.linalg.norm(points[ids]-q[:,None,:],axis=2)
            squared=actual**2
            if not (np.allclose(ds,actual,atol=3e-5,rtol=3e-5) or np.allclose(ds,squared,atol=3e-5,rtol=3e-5)):
                return False
            kth=tree.query(q,k=k)[0]
            kth=np.asarray(kth).reshape(len(q),k)[:,-1]
            return np.all(actual[:,-1] <= kth+3e-5*np.maximum(1,kth))
        if not check(solution['indices'],solution['distances'],queries):
            return False
        if 'boundary_indices' in solution or 'boundary_distances' in solution:
            if 'boundary_indices' not in solution or 'boundary_distances' not in solution or problem.get('distribution')!='hypercube_shell':
                return False
            d=points.shape[1]
            q=[]
            for j in range(d):
                z=np.zeros(d); z[j]=0; q.append(z)
                z=np.ones(d); z[j]=1; q.append(z)
            if not check(solution['boundary_indices'],solution['boundary_distances'],np.asarray(q)):
                return False
        return True
    except Exception:
        return False
