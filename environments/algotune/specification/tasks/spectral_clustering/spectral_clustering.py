# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from collections import deque as _deque
from typing import Any
import numpy as _np
import numpy as np
from numpy.linalg import eigh as _eigh
from scipy.spatial.distance import pdist, squareform
from sklearn import datasets
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score as _ari, normalized_mutual_info_score as _nmi, silhouette_score as _sil
from sklearn.metrics.pairwise import polynomial_kernel, rbf_kernel
from tasklib.base import register_task, Task

@register_task('spectral_clustering')
class SpectralClusteringTask(Task):

    def __init__(self, **kwargs):
        """
        Initialize the Spectral Clustering task.

        In this task, you are given a similarity matrix or graph data where nodes are connected
        with weighted edges. Your goal is to perform spectral clustering to identify clusters or
        communities in the data. Spectral clustering works by using the eigenvectors of the
        Laplacian matrix derived from the similarity matrix.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=42) -> dict[str, Any]:
        """
        Generate a random spectral clustering problem.

        This method generates a similarity matrix from underlying cluster structure.
        The complexity and characteristics are determined by the input 'n'.

        :param n: Base scaling parameter controlling complexity (e.g., related to number of samples/clusters).
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the spectral clustering problem.
        """
        logging.debug(f'Generating spectral clustering problem with n={n}, random_seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        n_samples = random.randint(n * 15, n * 25)
        n_clusters = random.randint(max(2, int(n / 3)), max(3, int(n * 1.5)))
        dimensionality = random.randint(max(2, int(n / 2)), max(3, n * 2))
        possible_structures = ['gaussian', 'blobs']
        if dimensionality >= 2:
            possible_structures.extend(['circles', 'moons'])
        if dimensionality >= 2 and n_clusters > 1:
            possible_structures.append('anisotropic')
        cluster_structure = random.choice(possible_structures)
        if cluster_structure in ['circles', 'moons']:
            n_clusters = 2
        noise_level = random.uniform(0.05, 0.7)
        connectivity_pattern = random.choice(['rbf', 'poly', 'knn', 'epsilon'])
        if connectivity_pattern == 'rbf':
            connectivity_strength = random.uniform(0.5, 2.0)
        elif connectivity_pattern == 'poly':
            connectivity_strength = random.uniform(1.0, 4.0)
        elif connectivity_pattern == 'knn':
            connectivity_strength = random.uniform(0.03, 0.2)
        else:
            connectivity_strength = random.uniform(0.1, 0.4)
        imbalance_ratio = random.uniform(1.0, max(1.5, n / 1.5))
        features = None
        true_labels = None
        if cluster_structure == 'gaussian':
            centers = np.random.randn(n_clusters, dimensionality) * 5
            if n_clusters <= 0:
                samples_per_cluster = np.array([], dtype=int)
            elif abs(imbalance_ratio - 1.0) < 1e-06 or n_clusters == 1:
                samples_per_cluster = np.full(n_clusters, n_samples // n_clusters)
                samples_per_cluster[:n_samples % n_clusters] += 1
            else:
                base_sizes = np.power(imbalance_ratio, np.linspace(0, 1, n_clusters))
                normalized_sizes = base_sizes / np.sum(base_sizes) * n_samples
                samples_per_cluster = np.floor(normalized_sizes).astype(int)
                remainder = n_samples - np.sum(samples_per_cluster)
                fractional_parts = normalized_sizes - samples_per_cluster
                indices_to_add = np.argsort(fractional_parts)[-remainder:]
                samples_per_cluster[indices_to_add] += 1
                min_allowed_size = 1
                while np.any(samples_per_cluster < min_allowed_size):
                    zero_or_less_indices = np.where(samples_per_cluster < min_allowed_size)[0]
                    largest_indices = np.argsort(samples_per_cluster)[::-1]
                    can_steal = False
                    for steal_idx in largest_indices:
                        if samples_per_cluster[steal_idx] > min_allowed_size:
                            give_idx = zero_or_less_indices[0]
                            needed = min_allowed_size - samples_per_cluster[give_idx]
                            transfer = min(needed, samples_per_cluster[steal_idx] - min_allowed_size)
                            if transfer > 0:
                                samples_per_cluster[steal_idx] -= transfer
                                samples_per_cluster[give_idx] += transfer
                                can_steal = True
                                break
                    if not can_steal:
                        logging.warning('Could not enforce minimum cluster size while maintaining sample count. Falling back to equal distribution.')
                        samples_per_cluster = np.full(n_clusters, n_samples // n_clusters)
                        samples_per_cluster[:n_samples % n_clusters] += 1
                        break
                if np.sum(samples_per_cluster) != n_samples:
                    logging.error('Sample allocation failed sanity check. Falling back to equal distribution.')
                    samples_per_cluster = np.full(n_clusters, n_samples // n_clusters)
                    samples_per_cluster[:n_samples % n_clusters] += 1
            features = np.zeros((n_samples, dimensionality))
            true_labels = np.zeros(n_samples, dtype=int)
            start_idx = 0
            for i in range(n_clusters):
                end_idx = start_idx + samples_per_cluster[i]
                if end_idx > n_samples:
                    end_idx = n_samples
                if start_idx >= end_idx:
                    continue
                count = end_idx - start_idx
                std_dev = 1.0 + noise_level * 2.0
                cluster_points = centers[i] + np.random.randn(count, dimensionality) * std_dev
                features[start_idx:end_idx] = cluster_points
                true_labels[start_idx:end_idx] = i
                start_idx = end_idx
        elif cluster_structure == 'circles':
            safe_n_samples = n_samples if n_samples % 2 == 0 else n_samples + 1
            (features, true_labels) = datasets.make_circles(n_samples=safe_n_samples, noise=noise_level * 0.1, factor=0.5, random_state=random_seed)
            if safe_n_samples != n_samples:
                features = features[:-1]
                true_labels = true_labels[:-1]
            if dimensionality > 2:
                extra_dims = np.random.randn(n_samples, dimensionality - 2) * (noise_level * 0.5)
                features = np.hstack((features, extra_dims))
        elif cluster_structure == 'moons':
            safe_n_samples = n_samples if n_samples % 2 == 0 else n_samples + 1
            (features, true_labels) = datasets.make_moons(n_samples=safe_n_samples, noise=noise_level * 0.1, random_state=random_seed)
            if safe_n_samples != n_samples:
                features = features[:-1]
                true_labels = true_labels[:-1]
            if dimensionality > 2:
                extra_dims = np.random.randn(n_samples, dimensionality - 2) * (noise_level * 0.5)
                features = np.hstack((features, extra_dims))
        elif cluster_structure == 'blobs':
            (features, true_labels) = datasets.make_blobs(n_samples=n_samples, n_features=dimensionality, centers=n_clusters, cluster_std=0.5 + noise_level * 1.5, random_state=random_seed)
        elif cluster_structure == 'anisotropic':
            safe_n_clusters = max(1, n_clusters)
            (features, true_labels) = datasets.make_blobs(n_samples=n_samples, n_features=dimensionality, centers=safe_n_clusters, cluster_std=0.5 + noise_level * 1.5, random_state=random_seed)
            transformation = np.random.randn(dimensionality, dimensionality)
            features = np.dot(features, transformation)
            if safe_n_clusters != n_clusters:
                n_clusters = safe_n_clusters
        else:
            raise ValueError(f'Unknown cluster structure: {cluster_structure}')
        if features is None:
            raise RuntimeError('Feature generation failed for the selected cluster structure.')
        if connectivity_pattern == 'rbf':
            gamma = connectivity_strength / dimensionality
            similarity_matrix = rbf_kernel(features, gamma=gamma)
        elif connectivity_pattern == 'poly':
            degree = max(2, int(connectivity_strength))
            similarity_matrix = polynomial_kernel(features, degree=degree)
            sim_min = similarity_matrix.min()
            sim_max = similarity_matrix.max()
            if sim_max > sim_min:
                similarity_matrix = (similarity_matrix - sim_min) / (sim_max - sim_min)
            else:
                similarity_matrix = np.ones_like(similarity_matrix)
        elif connectivity_pattern == 'knn':
            k = max(1, min(n_samples - 1, int(connectivity_strength * n_samples)))
            similarity_matrix = np.zeros((n_samples, n_samples))
            if n_samples > 1:
                distances = squareform(pdist(features))
                np.fill_diagonal(distances, np.inf)
                for i in range(n_samples):
                    if np.all(np.isinf(distances[i])):
                        neighbors = []
                    else:
                        max_dist_i = np.max(distances[i][np.isfinite(distances[i])]) if np.any(np.isfinite(distances[i])) else 1.0
                        if max_dist_i == 0:
                            max_dist_i = 1.0
                        valid_indices = np.where(np.isfinite(distances[i]))[0]
                        sorted_indices = np.argsort(distances[i][valid_indices])
                        neighbors = valid_indices[sorted_indices[:k]]
                        for j in neighbors:
                            similarity = 1.0 - distances[i, j] / max_dist_i
                            similarity_matrix[i, j] = max(similarity_matrix[i, j], similarity)
                            similarity_matrix[j, i] = similarity_matrix[i, j]
            else:
                similarity_matrix = np.ones((n_samples, n_samples))
        elif connectivity_pattern == 'epsilon':
            if n_samples > 1:
                distances = squareform(pdist(features))
                epsilon = np.percentile(distances[np.triu_indices(n_samples, k=1)], 100 * connectivity_strength)
                if epsilon == 0:
                    epsilon = 1e-06
                similarity_matrix = np.exp(-distances ** 2 / (2 * epsilon ** 2))
                similarity_matrix[distances > epsilon] = 0
            else:
                similarity_matrix = np.ones((n_samples, n_samples))
        else:
            raise ValueError(f'Unknown connectivity pattern: {connectivity_pattern}')
        similarity_matrix = np.clip((similarity_matrix + similarity_matrix.T) / 2, 0, 1)
        np.fill_diagonal(similarity_matrix, 1.0)
        problem = {'n_clusters': n_clusters, 'similarity_matrix': similarity_matrix}
        logging.debug(f'Generated spectral clustering problem with {n_samples} samples, {n_clusters} clusters, and {dimensionality} dimensions.')
        return problem

    def solve(self, problem: dict[str, Any]) -> dict[str, Any]:
        """
        Solve the spectral clustering problem using sklearn's SpectralClustering.

        Uses the similarity matrix and the target number of clusters from the problem.

        :param problem: A dictionary representing the spectral clustering problem.
                       Requires keys: "similarity_matrix", "n_clusters".
        :return: A dictionary containing the solution:
                "labels": numpy array of predicted cluster labels.
        """
        similarity_matrix = problem['similarity_matrix']
        n_clusters = problem['n_clusters']
        if not isinstance(similarity_matrix, np.ndarray) or similarity_matrix.ndim != 2 or similarity_matrix.shape[0] != similarity_matrix.shape[1]:
            raise ValueError('Invalid similarity matrix provided.')
        if not isinstance(n_clusters, int) or n_clusters < 1:
            raise ValueError('Invalid number of clusters provided.')
        if n_clusters >= similarity_matrix.shape[0]:
            logging.warning(f'n_clusters ({n_clusters}) >= n_samples ({similarity_matrix.shape[0]}). Returning trivial solution.')
            labels = np.arange(similarity_matrix.shape[0])
        elif similarity_matrix.shape[0] == 0:
            logging.warning('Empty similarity matrix provided. Returning empty labels.')
            labels = np.array([], dtype=int)
        else:
            model = SpectralClustering(n_clusters=n_clusters, affinity='precomputed', assign_labels='kmeans', random_state=42)
            try:
                labels = model.fit_predict(similarity_matrix)
            except Exception as e:
                logging.error(f'SpectralClustering failed: {e}')
                labels = np.zeros(similarity_matrix.shape[0], dtype=int)
        solution = {'labels': labels}
        return solution
