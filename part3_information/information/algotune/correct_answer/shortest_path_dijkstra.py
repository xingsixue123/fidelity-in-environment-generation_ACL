import numpy as np
import scipy.sparse
from scipy.sparse.csgraph import shortest_path

class Solver:
    def solve(self, problem, **kw):
        G = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]),
                                    shape=tuple(problem["shape"]))
        D = shortest_path(G, method="D", directed=True)
        L = D.astype(object)
        L[np.isinf(D)] = None
        return {"distance_matrix": L.tolist()}
