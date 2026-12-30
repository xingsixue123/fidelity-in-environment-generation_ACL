import numpy as np

ALPHA = 0.1


def _objective(X, y, w, alpha=ALPHA):
    r = y - X @ w
    return float(r @ r) / (2.0 * len(y)) + alpha * float(np.sum(np.abs(w)))


def _reference_optimum(X, y, alpha=ALPHA):
    """Accurate minimiser of (1/2n)||y-Xw||^2 + alpha*||w||_1 (no intercept)."""
    from sklearn import linear_model
    best = None
    for tol in (1e-12, 1e-14):
        try:
            clf = linear_model.Lasso(alpha=alpha, fit_intercept=False, tol=tol, max_iter=200000)
            clf.fit(X, y)
            w = np.asarray(clf.coef_, dtype=np.float64).ravel()
            val = _objective(X, y, w, alpha)
            if best is None or val < best[0]:
                best = (val, w)
            break
        except Exception:
            continue
    return best


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=np.float64)
        y = np.asarray(problem["y"], dtype=np.float64).ravel()
        if X.ndim != 2 or X.shape[0] != y.shape[0]:
            return False
        d = X.shape[1]
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        w = np.asarray(solution)
        if w.dtype.kind not in "iuf":
            return False
        w = w.astype(np.float64)
        if w.ndim == 2 and 1 in w.shape:
            w = w.ravel()
        if w.shape != (d,) or not np.all(np.isfinite(w)):
            return False
        alpha = float(problem.get("alpha", ALPHA)) if isinstance(problem, dict) else ALPHA
        ref = _reference_optimum(X, y, alpha)
        if ref is None:
            return False
        p_star, w_star = ref
        p_sol = _objective(X, y, w, alpha)
        # objective must be within 1e-5 (relative) of the optimum; the strongly-convex-on-support
        # structure of the problem then pins the coefficients down to ~1e-3.
        return bool(p_sol <= p_star * (1.0 + 1e-5) + 1e-10)
    except Exception:
        return False
