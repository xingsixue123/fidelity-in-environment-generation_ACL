import numpy as np
from scipy.spatial import ConvexHull


class Solver:
    def solve(self, problem, **kwargs):
        points = np.asarray(problem["points"])
        vertices = ConvexHull(points).vertices
        return {
            "hull_vertices": vertices.tolist(),
            "hull_points": points[vertices].tolist(),
        }
