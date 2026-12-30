import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        w = np.asarray(solution, dtype=float)
        if X.ndim != 2 or y.shape != (X.shape[0],) or w.shape != (X.shape[1],):
            return False
        if not all(np.all(np.isfinite(a)) for a in (X, y, w)):
            return False
        alpha = float(problem.get("alpha", 0.1))
        n = len(y)
        residual = X @ w - y
        actual = float(residual @ residual / (2.0 * n) + alpha * np.abs(w).sum())
        model = Lasso(alpha=alpha, fit_intercept=False, tol=1e-10, max_iter=100000)
        model.fit(X, y)
        reference_w = model.coef_
        reference_residual = X @ reference_w - y
        best = float(reference_residual @ reference_residual / (2.0 * n)
                     + alpha * np.abs(reference_w).sum())
        if actual > best + 3e-6 * max(1.0, abs(best)):
            return False
        gradient = X.T @ residual / n
        nonzero = np.abs(w) > 1e-8
        kkt_error = np.maximum(np.abs(gradient) - alpha, 0.0)
        kkt_error[nonzero] = np.abs(gradient[nonzero] + alpha * np.sign(w[nonzero]))
        scale = max(1.0, alpha, float(np.max(np.abs(gradient), initial=0.0)))
        return bool(np.max(kkt_error, initial=0.0) <= 2e-5 * scale)
    except Exception:
        return False
