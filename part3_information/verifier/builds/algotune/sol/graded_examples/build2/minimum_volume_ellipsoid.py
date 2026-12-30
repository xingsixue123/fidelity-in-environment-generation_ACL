import numpy as np
import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        n, d = points.shape
        X = np.asarray(solution['ellipsoid']['X'], dtype=float)
        Y = np.asarray(solution['ellipsoid']['Y'], dtype=float)
        objective = float(solution['objective_value'])
        if X.shape != (d, d) or Y.shape != (d,) or not np.isfinite(X).all() or not np.isfinite(Y).all() or not np.isfinite(objective):
            return False
        if np.linalg.norm(X-X.T, ord=np.inf) > 1e-5 or np.linalg.eigvalsh((X+X.T)/2)[0] <= 0:
            return False
        if np.max(np.linalg.norm(points @ X.T + Y, axis=1)) > 1 + 2e-4:
            return False
        sign, logdet = np.linalg.slogdet(X)
        if sign <= 0 or abs(objective + logdet) > 5e-4:
            return False
        V = cp.Variable((d, d), symmetric=True)
        z = cp.Variable(d)
        model = cp.Problem(cp.Minimize(-cp.log_det(V)), [cp.norm(V @ points[i] + z, 2) <= 1 for i in range(n)])
        model.solve(solver=cp.CLARABEL, verbose=False)
        return bool(model.status in ('optimal', 'optimal_inaccurate') and -logdet <= model.value + 3e-3)
    except Exception:
        return False
