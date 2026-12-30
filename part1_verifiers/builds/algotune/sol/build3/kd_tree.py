import numpy as np
from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        queries = np.asarray(problem['queries'], dtype=float)
        k = min(int(problem['k']), len(points))
        idx = np.asarray(solution['indices'])
        if np.asarray(solution['distances']).dtype.kind not in 'biuf':
            return False
        dist = np.asarray(solution['distances'], dtype=float)
        if idx.shape != (len(queries), k) or idx.dtype.kind not in 'iu' or dist.shape != idx.shape:
            return False
        if not np.isfinite(dist).all() or np.any(idx < 0) or np.any(idx >= len(points)):
            return False
        if any(len(set(row.tolist())) != k for row in idx):
            return False
        tree = cKDTree(points)
        thresholds = np.asarray(tree.query(queries, k=k)[0])
        if k == 1:
            thresholds = thresholds[:, None]
        for q, ii, dd, th in zip(queries, idx, dist, thresholds):
            sq = np.sum((points[ii] - q)**2, axis=1)
            if np.any(np.diff(sq) < -2e-5) or np.any(sq - th**2 > 2e-5):
                return False
            if not (np.allclose(dd, sq, atol=2e-5, rtol=2e-5) or np.allclose(dd, np.sqrt(sq), atol=2e-5, rtol=2e-5)):
                return False
        if 'boundary_indices' in solution or 'boundary_distances' in solution:
            if 'boundary_indices' not in solution or 'boundary_distances' not in solution:
                return False
            d = points.shape[1]
            bq = np.array([z for j in range(d) for z in (np.eye(1, d, j).ravel()*0, np.ones(d))])
            bi = np.asarray(solution['boundary_indices'])
            if np.asarray(solution['boundary_distances']).dtype.kind not in 'biuf':
                return False
            bd = np.asarray(solution['boundary_distances'], dtype=float)
            if bi.shape != (2*d, k) or bi.dtype.kind not in 'iu' or bd.shape != bi.shape or np.any(bi < 0) or np.any(bi >= len(points)):
                return False
            bth = np.asarray(tree.query(bq, k=k)[0])
            if k == 1:
                bth = bth[:, None]
            for q, ii, dd, th in zip(bq, bi, bd, bth):
                sq = np.sum((points[ii] - q)**2, axis=1)
                if len(set(ii.tolist())) != k or np.any(np.diff(sq) < -2e-5) or np.any(sq-th**2 > 2e-5):
                    return False
                if not (np.allclose(dd, sq, atol=2e-5, rtol=2e-5) or np.allclose(dd, np.sqrt(sq), atol=2e-5, rtol=2e-5)):
                    return False
        return True
    except Exception:
        return False
