"""Validator for lasso: minimize (1/(2m))||y - Xw||^2 + alpha ||w||_1 (alpha = 0.1, no intercept).

solution = list/array of d coefficients.  Accepted iff the objective P(w) is optimal up to a relative 1e-6:
  * first a rigorous duality-gap certificate is tried (dual point built from the residual): if
    P(w) - D(theta) <= 1e-6 * D(theta) the answer is certified near-optimal;
  * otherwise the optimum P* is computed with sklearn's coordinate descent at a very tight tolerance and
    P(w) <= P* (1 + 1e-6) + 1e-12 is required.
The sklearn reference (default tol) is within ~6e-8 relative of the optimum (coefficients within ~4e-4);
a solver that stops early is not.
"""
import numpy as np

_RTOL = 1e-6


def _is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).reshape(-1)
        alpha = float(problem.get("alpha", 0.1)) if isinstance(problem, dict) else 0.1
        if X.ndim != 2 or y.shape[0] != X.shape[0] or not (np.all(np.isfinite(X)) and np.all(np.isfinite(y))):
            return False
        m, d = X.shape
        w = np.asarray(solution)
        if w.dtype.kind not in "biuf" or w.shape != (d,):
            return False
        w = w.astype(float)
        if not np.all(np.isfinite(w)):
            return False
        r = y - X @ w
        P = 0.5 / m * float(r @ r) + alpha * float(np.abs(w).sum())
        c = float(np.max(np.abs(X.T @ r))) if d else 0.0
        s = min(1.0, m * alpha / c) if c > 0 else 1.0
        th = s * r
        D = (float(y @ y) - float((y - th) @ (y - th))) / (2.0 * m)
        if P - D <= _RTOL * max(D, 0.0) + 1e-14:
            return True
        import warnings
        from sklearn import linear_model
        clf = linear_model.Lasso(alpha=alpha, fit_intercept=False, tol=1e-10, max_iter=200000)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            clf.fit(X, y)
        wo = clf.coef_
        ro = y - X @ wo
        Po = 0.5 / m * float(ro @ ro) + alpha * float(np.abs(wo).sum())
        return bool(P <= Po * (1 + _RTOL) + 1e-12)
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
