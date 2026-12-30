import numpy as np
import cvxpy as cp


def _reference_objective(problem):
    points = np.asarray(problem['points'], dtype=float)
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ('optimal', 'optimal_inaccurate') or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        if points.ndim != 2 or points.shape[0] == 0:
            return False
        n, d = points.shape
        if not isinstance(solution, dict) or 'ellipsoid' not in solution or 'objective_value' not in solution:
            return False
        ell = solution['ellipsoid']
        if not isinstance(ell, dict) or 'X' not in ell or 'Y' not in ell:
            return False
        X = np.asarray(ell['X'], dtype=float)
        Y = np.asarray(ell['Y'], dtype=float).reshape(-1)
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
            return False
        obj = float(solution['objective_value'])
        if not np.isfinite(obj):
            return False

        scale = max(1.0, float(np.max(np.abs(X))))
        if not np.allclose(X, X.T, rtol=0.0, atol=1e-7 * scale):
            return False
        ev = np.linalg.eigvalsh((X + X.T) / 2.0)
        if np.min(ev) <= 1e-10 * scale:
            return False

        norms = np.linalg.norm(X @ points.T + Y[:, None], axis=0)
        if np.max(norms) > 1.0 + 1e-6:
            return False

        sign, logdet = np.linalg.slogdet((X + X.T) / 2.0)
        if sign <= 0:
            return False
        recomputed = -float(logdet)
        if not np.isclose(obj, recomputed, rtol=1e-6, atol=1e-6):
            return False

        ref = _reference_objective(problem)
        if ref is None:
            return False
        return obj <= ref + 1e-4 * (1.0 + abs(ref))
    except Exception:
        return False
