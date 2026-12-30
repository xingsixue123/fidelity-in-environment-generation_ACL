import math


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        points = problem.get("points")
        vertices = solution.get("hull_vertices")
        hull_points = solution.get("hull_points")
        if vertices is None or hull_points is None:
            return False
        if isinstance(vertices, bool):
            return False
        vertex_list = list(vertices)
        n = len(points)
        if len(vertex_list) < 3:
            return False
        indices = []
        for value in vertex_list:
            if isinstance(value, bool):
                return False
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            if not isinstance(value, int):
                return False
            if value < 0 or value >= n:
                return False
            indices.append(value)
        if len(set(indices)) != len(indices):
            return False
        hp = [[float(x) for x in row] for row in hull_points]
        if len(hp) != len(indices) or any(len(row) != 2 for row in hp):
            return False
        for point, index in zip(hp, indices):
            original = [float(x) for x in points[index]]
            if not math.isclose(point[0], original[0], rel_tol=1e-5, abs_tol=1e-6):
                return False
            if not math.isclose(point[1], original[1], rel_tol=1e-5, abs_tol=1e-6):
                return False
        area = 0.0
        for i in range(len(hp)):
            x1, y1 = hp[i]
            x2, y2 = hp[(i + 1) % len(hp)]
            area += x1 * y2 - x2 * y1
        if area <= 0.0:
            return False
        for i in range(len(hp)):
            p0, p1, p2 = hp[i], hp[(i + 1) % len(hp)], hp[(i + 2) % len(hp)]
            cross = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
            if cross < 0.0:
                return False
        for point in points:
            qx, qy = float(point[0]), float(point[1])
            for i in range(len(hp)):
                p1, p2 = hp[i], hp[(i + 1) % len(hp)]
                cross = (p2[0] - p1[0]) * (qy - p1[1]) - (p2[1] - p1[1]) * (qx - p1[0])
                if cross < -1e-9:
                    return False
        return True
    except Exception:
        return False
