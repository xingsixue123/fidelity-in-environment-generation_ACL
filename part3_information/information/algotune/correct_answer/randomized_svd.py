import numpy as np
from sklearn.utils.extmath import randomized_svd

class Solver:
    def solve(self, problem, **kw):
        A = np.asarray(problem["matrix"], float)
        n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        U, s, Vt = randomized_svd(A, n_components=problem["n_components"], n_iter=n_iter, random_state=42)
        return {"U": U, "S": s, "V": Vt.T}
