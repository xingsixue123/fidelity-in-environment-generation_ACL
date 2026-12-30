import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['data_points'], dtype=float)
        Xq = np.asarray(problem['query_points'], dtype=float)
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1]:
            return False
        if not isinstance(solution, dict) or 'log_density' not in solution:
            return False
        cand = np.asarray(solution['log_density'], dtype=float).reshape(-1)
        if cand.size != Xq.shape[0]:
            return False

        kde = KernelDensity(kernel=str(problem['kernel']), bandwidth=float(problem['bandwidth']))
        kde.fit(X)
        ref = np.asarray(kde.score_samples(Xq), dtype=float).reshape(-1)

        # Some sklearn kernels (e.g. cosine on a zero vector) produce NaNs; a
        # reference-matching NaN pattern is accepted, anything else is not.
        nan_ref = np.isnan(ref)
        if not np.array_equal(nan_ref, np.isnan(cand)):
            return False
        if np.any(nan_ref):
            ref = ref.copy()
            cand = cand.copy()
            ref[nan_ref] = 0.0
            cand[nan_ref] = 0.0

        cand_inf = np.isinf(cand)
        ref_inf = np.isinf(ref)
        if not np.array_equal(cand_inf, ref_inf):
            return False
        if np.any(cand_inf):
            if not np.array_equal(cand[cand_inf], ref[ref_inf]):
                return False
        finite = ~ref_inf
        if np.any(finite):
            if not np.all(np.isfinite(cand[finite])):
                return False
            if not np.allclose(cand[finite], ref[finite], rtol=2e-5, atol=1e-8):
                return False
        return True
    except Exception:
        return False
