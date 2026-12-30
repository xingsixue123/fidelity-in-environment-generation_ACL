# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from typing import Any
import numpy as np
from scipy.spatial import ConvexHull
from tasklib.base import register_task, Task

@register_task('convex_hull')
class ConvexHullTask(Task):

    def __init__(self, **kwargs):
        """
        Initialize the Convex Hull task.

        In this task, you are given a set of points in 2D space, and your goal is to compute the convex hull,
        which is the smallest convex polygon that contains all the points.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=42) -> dict[str, Any]:
        """
        Generate a random Convex Hull problem.

        The complexity and characteristics (distribution, shape, noise, etc.) are determined
        based on the complexity parameter 'n' and the random seed.

        :param n: Number of points to generate (influences complexity).
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the Convex Hull problem.
        """
        random.seed(random_seed)
        np.random.seed(random_seed)
        available_distributions = ['uniform', 'normal', 'grid', 'circle', 'clusters', 'known_simple', 'known_complex']
        if n < 10:
            weights = [0.2, 0.1, 0.1, 0.1, 0.1, 0.2, 0.2]
        elif n < 50:
            weights = [0.25, 0.15, 0.15, 0.1, 0.15, 0.1, 0.1]
        else:
            weights = [0.3, 0.2, 0.15, 0.15, 0.1, 0.05, 0.05]
        distribution_type = random.choices(available_distributions, weights=weights, k=1)[0]
        if distribution_type == 'known_simple' and n < 4:
            n = 4
        if distribution_type == 'known_complex' and n < 10:
            n = 10
        boundary_points = random.random() < 0.3 + min(0.5, n / 100.0)
        shape = random.choice(['square', 'circle', 'triangle', 'cross']) if distribution_type == 'uniform' else 'square'
        noise_level = random.uniform(0, 0.05 + min(0.3, n / 200.0))
        outliers = random.randint(0, max(0, n // 10))
        cluster_count = random.randint(2, max(3, n // 8)) if distribution_type == 'clusters' else 1
        logging.debug(f'Generating Convex Hull problem with n={n} points, derived distribution={distribution_type}, shape={shape}, noise={noise_level:.2f}, outliers={outliers}, clusters={cluster_count}, seed={random_seed}')
        points = []
        if distribution_type == 'uniform':
            if shape == 'square':
                points = np.random.rand(n, 2)
            elif shape == 'circle':
                r = np.sqrt(np.random.rand(n))
                theta = np.random.rand(n) * 2 * np.pi
                points = np.vstack([r * np.cos(theta), r * np.sin(theta)]).T
                points = (points + 1) / 2
            elif shape == 'triangle':
                u = np.random.rand(n)
                v = np.random.rand(n)
                mask = u + v > 1
                u[mask] = 1 - u[mask]
                v[mask] = 1 - v[mask]
                points = np.vstack([u, v]).T
            elif shape == 'cross':
                x = np.random.rand(n)
                y = np.random.rand(n)
                if random.random() < 0.5:
                    x = 0.5 + (x - 0.5) * 0.2
                else:
                    y = 0.5 + (y - 0.5) * 0.2
                points = np.vstack([x, y]).T
        elif distribution_type == 'normal':
            points = np.random.randn(n, 2) * 0.15 + 0.5
            points = np.clip(points, 0, 1)
        elif distribution_type == 'grid':
            grid_size = int(np.ceil(np.sqrt(n)))
            x = np.linspace(0, 1, grid_size)
            y = np.linspace(0, 1, grid_size)
            (xx, yy) = np.meshgrid(x, y)
            grid_points = np.vstack([xx.flatten(), yy.flatten()]).T
            points = grid_points[:n]
            points += np.random.randn(*points.shape) * noise_level * 0.1
            points = np.clip(points, 0, 1)
        elif distribution_type == 'circle':
            theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
            radius = 0.4
            x = 0.5 + radius * np.cos(theta)
            y = 0.5 + radius * np.sin(theta)
            points = np.vstack([x, y]).T
            points += np.random.randn(*points.shape) * noise_level * radius
            points = np.clip(points, 0, 1)
        elif distribution_type == 'clusters':
            centers = np.random.rand(cluster_count, 2)
            points_per_cluster = n // cluster_count
            points = []
            for i in range(cluster_count):
                cluster_points = np.random.randn(points_per_cluster, 2) * 0.1 + centers[i]
                points.append(cluster_points)
            remaining = n - points_per_cluster * cluster_count
            if remaining > 0:
                extra_points = np.random.randn(remaining, 2) * 0.1 + centers[0]
                points.append(extra_points)
            points = np.vstack(points)
            points = np.clip(points, 0, 1)
        elif distribution_type == 'known_simple':
            if n >= 4:
                points = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], dtype=float)
                if n > 4:
                    extra_points = np.random.rand(n - 4, 2) * 0.8 + 0.1
                    points = np.vstack([points, extra_points])
        elif distribution_type == 'known_complex':
            if n >= 10:
                angles = np.linspace(0, 2 * np.pi, 10, endpoint=False)
                outer_radius = 0.45
                inner_radius = 0.2
                x = []
                y = []
                for (i, angle) in enumerate(angles):
                    r = outer_radius if i % 2 == 0 else inner_radius
                    x.append(0.5 + r * np.cos(angle))
                    y.append(0.5 + r * np.sin(angle))
                star_points = np.vstack([x, y]).T
                if n > 10:
                    extra_points = []
                    while len(extra_points) < n - 10:
                        point = np.random.rand(2) * 0.8 + 0.1
                        if (point[0] - 0.5) ** 2 + (point[1] - 0.5) ** 2 < (inner_radius * 1.2) ** 2:
                            extra_points.append(point)
                    extra_points = np.array(extra_points)
                    points = np.vstack([star_points, extra_points[:n - 10]])
                else:
                    points = star_points[:n]
        if boundary_points and n >= 8 and (distribution_type not in ['known_simple', 'known_complex']):
            corners = np.array([[0, 0], [1, 0], [1, 1], [0, 1]])
            indices = np.random.choice(len(points), size=min(4, len(points)), replace=False)
            points[indices] = corners
            if n >= 12:
                edges = np.array([[0.5, 0], [1, 0.5], [0.5, 1], [0, 0.5]])
                indices = np.random.choice(len(points), size=min(4, len(points)), replace=False)
                for i in range(min(4, len(indices))):
                    if indices[i] not in indices[:min(4, len(points))]:
                        points[indices[i]] = edges[i]
        if noise_level > 0 and distribution_type not in ['grid', 'circle']:
            points += np.random.randn(*points.shape) * noise_level * 0.1
            points = np.clip(points, 0, 1)
        if outliers > 0:
            outlier_points = np.random.rand(outliers, 2) * 3 - 1
            if len(points) > outliers:
                indices = np.random.choice(len(points), size=outliers, replace=False)
                points[indices] = outlier_points
            else:
                points = np.vstack([points, outlier_points[:len(points)]])
        points = np.unique(points, axis=0)
        while len(points) < n:
            new_points = np.random.rand(n - len(points), 2)
            points = np.vstack([points, new_points])
            points = np.unique(points, axis=0)
        min_required = 3
        if len(points) < min_required:
            logging.warning(f'Generated fewer than {min_required} unique points ({len(points)}). Adding random points to meet minimum.')
            while len(points) < min_required:
                new_point = np.random.rand(1, 2)
                if not np.any(np.all(points == new_point, axis=1)):
                    points = np.vstack([points, new_point])
        if n >= min_required:
            points = points[:n]
        problem = {'points': points}
        logging.debug(f'Generated Convex Hull problem with {len(points)} points.')
        return problem

    def solve(self, problem: dict[str, Any]) -> dict[str, Any]:
        """
        Solve the Convex Hull problem using scipy.spatial.ConvexHull.

        :param problem: A dictionary representing the Convex Hull problem.
        :return: A dictionary with keys:
                 "hull_vertices": List of indices of the points that form the convex hull.
                 "hull_points": List of coordinates of the points that form the convex hull.
        """
        points = problem['points']
        hull = ConvexHull(points)
        hull_vertices = hull.vertices.tolist()
        hull_points = points[hull.vertices].tolist()
        solution = {'hull_vertices': hull_vertices, 'hull_points': hull_points}
        return solution
