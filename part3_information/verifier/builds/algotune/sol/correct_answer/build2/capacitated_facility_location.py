import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem['fixed_costs'], dtype=float)
        capacity = np.asarray(problem['capacities'], dtype=float)
        demand = np.asarray(problem['demands'], dtype=float)
        transport = np.asarray(problem['transportation_costs'], dtype=float)
        nf, nc = len(fixed), len(demand)
        status = np.asarray(solution['facility_status'])
        assignment = np.asarray(solution['assignments'], dtype=float)
        objective = float(solution['objective_value'])
        if status.shape != (nf,) or status.dtype.kind not in 'biu' or np.any((status != 0) & (status != 1)):
            return False
        if assignment.shape != (nf, nc) or not np.isfinite(assignment).all() or not np.isfinite(objective):
            return False
        if not np.allclose(assignment, np.round(assignment), atol=1e-7, rtol=0):
            return False
        if np.any(assignment < -1e-7) or np.any(assignment > 1 + 1e-7):
            return False
        if not np.allclose(assignment.sum(axis=0), 1, atol=1e-7):
            return False
        if np.any(assignment > status[:, None] + 1e-7):
            return False
        if np.any(assignment @ demand > capacity * status + 1e-6):
            return False
        actual = float(fixed @ status + np.sum(transport * assignment))
        if abs(objective - actual) > 1e-6 * max(1, abs(actual)):
            return False
        # Integer program in y and x. Capacity implies x=0 at closed sites
        # because all generated demands are strictly positive.
        count = nf + nf * nc
        rows = nc + nf
        mat = lil_matrix((rows, count), dtype=float)
        for j in range(nc):
            for i in range(nf):
                mat[j, nf + i * nc + j] = 1
        for i in range(nf):
            mat[nc + i, i] = -capacity[i]
            mat[nc + i, nf + i * nc:nf + (i + 1) * nc] = demand
        lower = np.r_[np.ones(nc), np.full(nf, -np.inf)]
        upper = np.r_[np.ones(nc), np.zeros(nf)]
        result = milp(np.r_[fixed, transport.ravel()], integrality=np.ones(count),
                      bounds=Bounds(0, 1), constraints=LinearConstraint(mat.tocsr(), lower, upper),
                      options={'mip_rel_gap': 1e-7})
        return bool(result.success and actual <= result.fun + 1e-5 * max(1, abs(result.fun)))
    except BaseException:
        return False
