import numpy as np
import cvxpy as cp


def _reference_objective(points):
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ('optimal', 'optimal_inaccurate') or prob.value is None:
        raise ValueError
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        pts = np.asarray(problem['points'], dtype=float)
        if pts.ndim != 2 or pts.shape[0] == 0 or not np.all(np.isfinite(pts)):
            return False
        n, d = pts.shape
        ell = solution['ellipsoid']
        if not isinstance(ell, dict):
            return False
        X = np.asarray(ell['X'], dtype=float)
        Y = np.asarray(ell['Y'], dtype=float).ravel()
        if X.shape != (d, d) or Y.size != d:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
            return False
        scale = 1.0 + float(np.max(np.abs(X))) + float(np.max(np.abs(pts)))
        if np.max(np.abs(X - X.T)) > 1e-6 * scale:
            return False
        Xs = 0.5 * (X + X.T)
        eig = np.linalg.eigvalsh(Xs)
        if np.min(eig) <= -1e-7 * scale:
            return False
        # Ellipsoid contains every point.
        vals = pts @ Xs + Y
        norms = np.linalg.norm(vals, axis=1)
        if np.any(norms > 1.0 + 1e-5 * scale):
            return False
        if np.min(eig) <= 0.0:
            return False
        logdet = float(np.sum(np.log(eig)))
        obj = -logdet
        reported = float(solution['objective_value'])
        if not np.isfinite(reported):
            return False
        if abs(reported - obj) > 1e-5 * (1.0 + abs(obj)):
            return False
        ref = _reference_objective(pts)
        if obj > ref + 1e-5 * (1.0 + abs(ref)):
            return False
        return True
    except Exception:
        return False
