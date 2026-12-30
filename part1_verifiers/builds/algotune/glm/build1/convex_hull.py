import numpy as np

from _validator_utils import finite_array, matrix_pair_close, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("hull_vertices", "hull_points")):
            return False
        points = finite_array(problem["points"])
        if points is None or points.ndim != 2 or points.shape[1] != 2:
            return False
        n_points = points.shape[0]
        vertices = np.asarray(solution["hull_vertices"])
        hull_points = finite_array(solution["hull_points"])
        if hull_points is None or vertices.ndim != 1 or hull_points.ndim != 2 or hull_points.shape[1] != 2:
            return False
        if hull_points.shape[0] != vertices.size or hull_points.shape[0] < 3:
            return False
        rounded = np.rint(vertices)
        if not np.all(np.isfinite(vertices)) or not np.allclose(vertices, rounded, atol=0, rtol=0):
            return False
        vertices = rounded.astype(np.int64)
        if np.any(vertices < 0) or np.any(vertices >= n_points) or np.unique(vertices).size != vertices.size:
            return False
        if not matrix_pair_close(hull_points, points[vertices], atol=1e-6, rtol=1e-6):
            return False
        previous = hull_points
        current = np.roll(hull_points, -1, axis=0)
        following = np.roll(hull_points, -2, axis=0)
        cross_products = np.cross(current - previous, following - current)
        scale = max(1.0, float(np.max(np.linalg.norm(hull_points - np.mean(hull_points, axis=0), axis=1))))
        tolerance = 1e-10 * scale * scale
        if np.any(cross_products <= tolerance):
            return False
        signed_area = float(np.sum(hull_points[:, 0] * np.roll(hull_points[:, 1], -1) - np.roll(hull_points[:, 0], -1) * hull_points[:, 1]))
        if signed_area <= 2.0 * tolerance:
            return False
        for point in points:
            relative = np.roll(hull_points, -1, axis=0) - hull_points
            offsets = point - hull_points
            crosses = np.cross(relative, offsets)
            if np.any(crosses < -tolerance * max(1.0, np.linalg.norm(relative, axis=1).max() * np.linalg.norm(offsets))):
                return False
        return True
    except Exception:
        return False

