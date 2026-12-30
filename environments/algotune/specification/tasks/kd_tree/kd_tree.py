# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from typing import Any
import faiss
import numpy as np
from tasklib.base import register_task, Task

@register_task('kd_tree')
class KDTree(Task):

    def __init__(self, **kwargs):
        """
        Initialize the KD-tree construction and search task.

        In this task, you are given a set of points in d-dimensional space and query points.
        Your goal is to construct a KD-tree data structure for efficient nearest neighbor search
        and use it to find the k nearest neighbors for each query point.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int) -> dict[str, Any]:
        """
        Generate a random set of points and query points with flexible parameters.

        Defaults for n_points, n_queries, dim, k, distribution, point_config are set internally based on n.

        :param n: Base scaling parameter for the dataset size
        :param random_seed: Seed for reproducibility
        :return: A dictionary representing the KD-tree problem
        """
        logging.debug(f'Generating KD-tree problem with n={n}, seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        n_points = n * 100
        n_queries = max(10, n * 10)
        dim = max(2, n // 2)
        k = min(10, n_points // 10)
        distribution = 'uniform'
        point_config = {}
        if distribution == 'uniform':
            points = np.random.uniform(0, 1, (n_points, dim))
            queries = np.random.uniform(0, 1, (n_queries, dim))
        elif distribution == 'normal':
            mean = point_config.get('mean', np.zeros(dim))
            std = point_config.get('std', 1.0)
            points = np.random.normal(mean, std, (n_points, dim))
            queries = np.random.normal(mean, std, (n_queries, dim))
        elif distribution == 'cluster':
            n_centers = point_config.get('centers', min(5, dim))
            cluster_std = point_config.get('cluster_std', 0.1)
            centers = np.random.uniform(0, 1, (n_centers, dim))
            points = np.zeros((n_points, dim))
            cluster_indices = np.random.choice(n_centers, n_points)
            for i in range(n_points):
                points[i] = centers[cluster_indices[i]] + np.random.normal(0, cluster_std, dim)
            queries = np.zeros((n_queries, dim))
            query_cluster_indices = np.random.choice(n_centers, n_queries)
            for i in range(n_queries):
                queries[i] = centers[query_cluster_indices[i]] + np.random.normal(0, cluster_std, dim)
        elif distribution == 'linear':
            slope = point_config.get('slope', np.ones(dim) / np.sqrt(dim))
            noise = point_config.get('noise', 0.1)
            t = np.random.uniform(0, 1, n_points)
            points = np.outer(t, slope) + np.random.normal(0, noise, (n_points, dim))
            t_queries = np.random.uniform(0, 1, n_queries)
            queries = np.outer(t_queries, slope) + np.random.normal(0, noise, (n_queries, dim))
        elif distribution == 'grid':
            spacing = point_config.get('spacing', 0.1)
            jitter = point_config.get('jitter', 0.01)
            points_per_dim = max(2, int(np.floor(n_points ** (1 / dim))))
            actual_n_points = points_per_dim ** dim
            n_points = min(n_points, actual_n_points)
            grid_coords = np.linspace(0, 1 - spacing, points_per_dim)
            grid_points = np.array(np.meshgrid(*[grid_coords for _ in range(dim)])).T.reshape(-1, dim)
            if len(grid_points) > n_points:
                indices = np.random.choice(len(grid_points), n_points, replace=False)
                grid_points = grid_points[indices]
            points = grid_points + np.random.uniform(-jitter, jitter, (len(grid_points), dim))
            queries = np.random.uniform(0, 1, (n_queries, dim))
        elif distribution == 'hypercube_shell':
            points = np.zeros((n_points, dim))
            for i in range(n_points):
                face_dim = random.randint(0, dim - 1)
                face_value = random.choice([0, 1])
                point = np.random.uniform(0, 1, dim)
                point[face_dim] = face_value
                noise = np.random.normal(0, 0.01, dim)
                noise[face_dim] = 0
                points[i] = point + noise
            points = np.clip(points, 0, 1)
            queries = np.random.uniform(0, 1, (n_queries, dim))
        elif distribution == 'skewed':
            skew_factor = point_config.get('skew_factor', 2.0)
            points = np.random.beta(1, skew_factor, (n_points, dim))
            queries = np.random.uniform(0, 1, (n_queries, dim))
        elif distribution == 'sparse':
            sparsity = point_config.get('sparsity', 0.9)
            points = np.zeros((n_points, dim))
            for i in range(n_points):
                non_zero_dims = np.random.choice(dim, int(dim * (1 - sparsity)), replace=False)
                points[i, non_zero_dims] = np.random.uniform(0, 1, len(non_zero_dims))
            queries = np.zeros((n_queries, dim))
            for i in range(n_queries):
                non_zero_dims = np.random.choice(dim, int(dim * (1 - sparsity)), replace=False)
                queries[i, non_zero_dims] = np.random.uniform(0, 1, len(non_zero_dims))
        elif distribution == 'outliers':
            outlier_percentage = point_config.get('outlier_percentage', 0.05)
            outlier_scale = point_config.get('outlier_scale', 5.0)
            main_count = int(n_points * (1 - outlier_percentage))
            points = np.random.uniform(0, 1, (n_points, dim))
            outlier_count = n_points - main_count
            outlier_indices = np.random.choice(n_points, outlier_count, replace=False)
            points[outlier_indices] = np.random.uniform(1, outlier_scale, (outlier_count, dim))
            queries = np.random.uniform(0, 1, (n_queries, dim))
            query_outlier_count = int(n_queries * outlier_percentage)
            outlier_query_indices = np.random.choice(n_queries, query_outlier_count, replace=False)
            queries[outlier_query_indices] = np.random.uniform(1, outlier_scale, (query_outlier_count, dim))
        elif distribution == 'duplicates':
            duplicate_percentage = point_config.get('duplicate_percentage', 0.2)
            unique_count = int(n_points * (1 - duplicate_percentage))
            unique_points = np.random.uniform(0, 1, (unique_count, dim))
            duplicate_count = n_points - unique_count
            duplicate_indices = np.random.choice(unique_count, duplicate_count, replace=True)
            duplicate_points = unique_points[duplicate_indices] + np.random.normal(0, 0.001, (duplicate_count, dim))
            points = np.vstack([unique_points, duplicate_points])
            np.random.shuffle(points)
            queries = np.random.uniform(0, 1, (n_queries, dim))
        else:
            raise ValueError(f'Unknown distribution type: {distribution}')
        k = min(k, n_points)
        problem = {'k': k, 'points': points, 'queries': queries, 'distribution': distribution, 'point_config': point_config}
        logging.debug(f'Generated KD-tree problem with {n_points} points in {dim} dimensions, {n_queries} queries, distribution={distribution}')
        return problem

    def solve(self, problem: dict[str, Any]) -> dict[str, Any]:
        points = np.array(problem['points'])
        queries = np.array(problem['queries'])
        k = problem['k']
        dim = points.shape[1]
        index = faiss.IndexFlatL2(dim)
        index = faiss.IndexIDMap(index)
        index.add_with_ids(points.astype(np.float32), np.arange(len(points)))
        k = min(k, len(points))
        (distances, indices) = index.search(queries.astype(np.float32), k)
        solution = {'indices': indices.tolist(), 'distances': distances.tolist()}
        if problem.get('distribution') == 'hypercube_shell':
            bqs = []
            for d in range(dim):
                q0 = np.zeros(dim, dtype=np.float32)
                q0[d] = 0.0
                q1 = np.ones(dim, dtype=np.float32)
                q1[d] = 1.0
                bqs.extend([q0, q1])
            bqs = np.stack(bqs, axis=0)
            (bq_dist, bq_idx) = index.search(bqs, k)
            solution['boundary_distances'] = bq_dist.tolist()
            solution['boundary_indices'] = bq_idx.tolist()
        return solution
