import numpy as np
from sklearn.cluster import KMeans

class Solver:
    def solve(self, problem, **kw):
        X = np.asarray(problem["X"], float)
        return KMeans(n_clusters=problem["k"], n_init=3).fit(X).labels_.tolist()
