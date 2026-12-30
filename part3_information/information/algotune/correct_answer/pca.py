import numpy as np

class Solver:
    def solve(self, problem, **kw):
        X = np.asarray(problem["X"], float)
        X = X - X.mean(axis=0)
        k = problem["n_components"]
        _, _, Vt = np.linalg.svd(X, full_matrices=False)
        V = Vt[:k]
        # sklearn svd_flip sign convention (u-based)
        return V
