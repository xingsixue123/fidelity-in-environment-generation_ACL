import numpy as np
import cvxpy as cp

class Solver:
    def solve(self, problem, **kw):
        P = np.asarray(problem["points"], float)
        n, d = P.shape
        X = cp.Variable((d, d), symmetric=True)
        Y = cp.Variable(d)
        cons = [cp.norm(P @ X + Y[None, :], axis=1) <= 1]
        pr = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
        try:
            pr.solve(solver=cp.CLARABEL)
            if pr.status not in ("optimal", "optimal_inaccurate"):
                raise RuntimeError
            return {"objective_value": pr.value, "ellipsoid": {"X": X.value, "Y": Y.value}}
        except Exception:
            return {"objective_value": float("inf"),
                    "ellipsoid": {"X": np.nan * np.ones((d, d)), "Y": np.nan * np.ones(d)}}
