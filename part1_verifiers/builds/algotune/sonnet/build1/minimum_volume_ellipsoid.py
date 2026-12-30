"""Validator for minimum_volume_ellipsoid: ellipsoid {v : |X v + Y| <= 1} with X symmetric positive definite.

Checks: shapes, X symmetric PD, every point inside (|X a_i + Y| <= 1 + 1e-6), objective_value = -log det X,
and optimality: -log det X (after rescaling X so that the constraint holds exactly) is within 1e-5 (abs, relative to
max(1,|opt|)) of the optimum, which is computed with the CVXPY/Clarabel formulation of the reference (accuracy ~1e-8)."""
import numpy as np

FEAS_TOL = 1e-6
OBJ_TOL = 1e-5


def _real(x):
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        raise ValueError('non numeric')
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError('non finite')
    return a


def _reference_opt(points):
    import cvxpy as cp
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ('optimal', 'optimal_inaccurate'):
        return None
    Xv = np.asarray(X.value)
    Yv = np.asarray(Y.value)
    # rescale to exact feasibility
    m = np.max(np.linalg.norm(points @ Xv.T + Yv[None, :], axis=1))
    return float(-np.linalg.slogdet(Xv)[1] + d * np.log(max(m, 1e-300)))


def is_solution(problem, solution):
    try:
        pts = _real(problem['points'])
        if pts.ndim != 2:
            return False
        n, d = pts.shape
        if not isinstance(solution, dict) or 'ellipsoid' not in solution or 'objective_value' not in solution:
            return False
        ell = solution['ellipsoid']
        if not isinstance(ell, dict) or 'X' not in ell or 'Y' not in ell:
            return False
        X = _real(ell['X'])
        Y = _real(ell['Y'])
        if X.ndim == 0:
            X = X.reshape(1, 1)
        if Y.ndim == 2 and 1 in Y.shape:
            Y = Y.reshape(-1)
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        obj = solution['objective_value']
        if isinstance(obj, (bool, np.bool_)) or not isinstance(obj, (int, float, np.integer, np.floating)):
            return False
        obj = float(obj)
        if not np.isfinite(obj):
            return False
        # symmetric positive definite
        sc = max(1.0, np.max(np.abs(X)))
        if np.max(np.abs(X - X.T)) > 1e-6 * sc:
            return False
        Xs = (X + X.T) / 2.0
        lam = np.linalg.eigvalsh(Xs)
        if lam.min() <= 1e-12 * sc:
            return False
        logdet = float(np.sum(np.log(lam)))
        # reported objective is f0(X) = -log det X
        if abs(obj - (-logdet)) > 1e-5 * max(1.0, abs(logdet)):
            return False
        # containment
        norms = np.linalg.norm(pts @ X.T + Y[None, :], axis=1)
        m = float(norms.max())
        if m > 1.0 + FEAS_TOL:
            return False
        eff = -logdet + d * np.log(max(m, 1e-300)) if m > 1.0 else -logdet
        opt = _reference_opt(pts)
        if opt is None:
            return False
        return bool(eff <= opt + OBJ_TOL * max(1.0, abs(opt)))
    except Exception:
        return False
