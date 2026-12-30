"""Validator for lasso: w must (nearly) minimise (1/(2m))||y - Xw||^2 + 0.1*||w||_1.
The optimum is obtained with a very tight coordinate-descent solve; the objective gap must be <= 1e-6 relative."""
import warnings
import numpy as np

ALPHA = 0.1


def _obj(X, y, w):
    m = X.shape[0]
    r = y - X @ w
    return 0.5 / m * float(r @ r) + ALPHA * float(np.sum(np.abs(w)))


def is_solution(problem, solution):
    try:
        X = np.asarray(problem['X'], dtype=np.float64)
        y = np.asarray(problem['y'], dtype=np.float64).reshape(-1)
        m, d = X.shape
        w = np.asarray(solution)
        if w.dtype.kind not in 'fiu':
            return False
        w = w.astype(np.float64)
        if w.shape != (d,) or not np.all(np.isfinite(w)):
            return False
        from sklearn import linear_model
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            clf = linear_model.Lasso(alpha=ALPHA, fit_intercept=False, tol=1e-13, max_iter=200000)
            clf.fit(X, y)
        ws = np.asarray(clf.coef_, dtype=np.float64)
        val = _obj(X, y, w)
        # best known objective value (the zero vector is always a candidate)
        opt = min(_obj(X, y, ws), _obj(X, y, np.zeros(d)))
        return bool(val <= opt + 1e-6 * opt + 1e-12)
    except Exception:
        return False
