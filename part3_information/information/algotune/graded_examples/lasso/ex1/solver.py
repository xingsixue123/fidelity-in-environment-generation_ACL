import numpy as np
from sklearn.linear_model import Lasso


class Solver:
    def solve(self, problem, **kwargs):
        X = np.asarray(problem["X"], dtype=np.float64)
        y = np.asarray(problem["y"], dtype=np.float64)
        alpha = kwargs.get("alpha", 0.1)
        clf = Lasso(alpha=alpha, fit_intercept=False)
        clf.fit(X, y)
        return clf.coef_.tolist()
