import numpy as np

class Solver:
    def solve(self, problem, **kwargs):
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)

        M = B @ A.T
        U, _, Vt = np.linalg.svd(M, full_matrices=False)
        G = U @ Vt

        return {"solution": G.tolist()}
