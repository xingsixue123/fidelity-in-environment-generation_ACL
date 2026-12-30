# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from numbers import Real
from typing import Any
import numpy as np
from scipy.stats import multivariate_normal
from sklearn.exceptions import NotFittedError
from sklearn.neighbors import KernelDensity
from tasklib.base import register_task, Task

@register_task('kernel_density_estimation')
class KernelDensityEstimation(Task):

    def __init__(self, **kwargs):
        """
        Initialize the Kernel Density Estimation (KDE) task.

        In this task, given a set of data points X, a set of query points X_q,
        a kernel type, and a bandwidth, the goal is to estimate the probability
        density function from X and evaluate the log-density at the points in X_q.
        """
        super().__init__(**kwargs)
        self.available_kernels = ['gaussian', 'tophat', 'epanechnikov', 'exponential', 'linear', 'cosine']

    def _generate_data(self, distribution_type: str, num_points: int, dims: int, dist_params: dict | None=None) -> np.ndarray:
        """Internal helper to generate data based on distribution type."""
        if dist_params is None:
            dist_params = {}
        if distribution_type == 'normal':
            mean = dist_params.get('mean', np.zeros(dims))
            cov_base = dist_params.get('cov', np.eye(dims))
            if len(mean) != dims:
                mean = np.zeros(dims)
            cov_base = np.array(cov_base)
            if cov_base.shape != (dims, dims):
                cov_base = np.eye(dims)
            cov = cov_base + np.eye(dims) * 1e-06 if np.allclose(cov_base, np.eye(dims)) else cov_base
            try:
                return np.random.multivariate_normal(mean, cov, size=num_points)
            except np.linalg.LinAlgError:
                logging.warning('Covariance matrix not positive definite for normal generation, using identity.')
                return np.random.multivariate_normal(mean, np.eye(dims), size=num_points)
        elif distribution_type == 'uniform':
            low = dist_params.get('low', 0.0)
            high = dist_params.get('high', 1.0)
            return np.random.uniform(low, high, size=(num_points, dims))
        elif distribution_type == 'mixture':
            components = dist_params.get('components', [(0.5, 'normal', {'mean': np.zeros(dims) - 2, 'cov': np.eye(dims) * 0.5}), (0.5, 'normal', {'mean': np.zeros(dims) + 2, 'cov': np.eye(dims) * 0.5})])
            logging.debug(f'Generating mixture with components: {components}')
            data = np.zeros((num_points, dims))
            counts = np.random.multinomial(num_points, [comp[0] for comp in components])
            start_idx = 0
            for (i, (weight, comp_type, comp_params)) in enumerate(components):
                n_comp_points = counts[i]
                if n_comp_points > 0:
                    end_idx = start_idx + n_comp_points
                    if 'mean' in comp_params and len(comp_params['mean']) != dims:
                        comp_params['mean'] = np.resize(comp_params['mean'], dims)
                        logging.warning(f'Resized mean for component {i} to {dims} dims')
                    if 'cov' in comp_params and np.array(comp_params['cov']).shape != (dims, dims):
                        cov = np.array(comp_params['cov'])
                        comp_params['cov'] = np.resize(cov, (dims, dims)) * np.eye(dims)
                        logging.warning(f'Resized cov for component {i} to {dims}x{dims}')
                    data[start_idx:end_idx, :] = self._generate_data(comp_type, n_comp_points, dims, comp_params)
                    start_idx = end_idx
            return data
        elif distribution_type == 'analytical_normal':
            mean = dist_params.get('mean', np.zeros(dims))
            cov = np.array(dist_params.get('cov', np.eye(dims)))
            if len(mean) != dims:
                mean = np.zeros(dims)
            if cov.shape != (dims, dims):
                cov = np.eye(dims)
            try:
                return np.random.multivariate_normal(mean, cov, size=num_points)
            except np.linalg.LinAlgError:
                logging.warning('Covariance matrix not positive definite for analytical_normal, using identity.')
                return np.random.multivariate_normal(mean, np.eye(dims), size=num_points)
        elif distribution_type == 'analytical_uniform':
            low = dist_params.get('low', 0.0)
            high = dist_params.get('high', 1.0)
            return np.random.uniform(low, high, size=(num_points, dims))
        else:
            logging.warning(f"Unknown distribution type '{distribution_type}'. Falling back to standard normal.")
            return np.random.randn(num_points, dims)

    def generate_problem(self, n: int, random_seed: int=42) -> dict[str, Any]:
        """
        Generate a KDE problem instance.

        The complexity and characteristics (dimensions, sample sizes, distributions,
        kernel, bandwidth) are determined based on the complexity parameter 'n' and
        the random seed.

        :param n: Base scaling parameter controlling complexity.
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the KDE problem.
        """
        random.seed(random_seed)
        np.random.seed(random_seed)
        max_dims = 64
        dims = random.randint(1, min(max(2, n // 2), max_dims))
        num_points = random.randint(n * 5, n * 15)
        num_query_points = random.randint(n, n * 3)
        kernel = random.choice(self.available_kernels)
        bandwidth = random.uniform(0.1, 1.5) * np.sqrt(dims) * (1 + n / 100.0) ** 0.5
        possible_distributions = ['normal', 'uniform', 'mixture', 'analytical_normal', 'analytical_uniform']
        if n < 10:
            data_distribution = random.choices(possible_distributions, weights=[0.4, 0.3, 0.1, 0.1, 0.1], k=1)[0]
        else:
            data_distribution = random.choices(possible_distributions, weights=[0.3, 0.2, 0.2, 0.15, 0.15], k=1)[0]
        dist_params = None
        if data_distribution == 'normal' or data_distribution == 'analytical_normal':
            mean = np.random.randn(dims) * (n / 10.0)
            A = np.random.rand(dims, dims)
            cov = np.dot(A, A.transpose()) + np.eye(dims) * 0.001
            cov *= 1 + n / 50.0
            dist_params = {'mean': mean.tolist(), 'cov': cov.tolist()}
        elif data_distribution == 'uniform' or data_distribution == 'analytical_uniform':
            width = 1 + n / 5.0
            center = random.uniform(-n / 10.0, n / 10.0)
            dist_params = {'low': center - width / 2, 'high': center + width / 2}
        elif data_distribution == 'mixture':
            num_components = random.randint(2, max(3, n // 5))
            components = []
            weights = np.random.dirichlet(np.ones(num_components))
            for i in range(num_components):
                comp_type = random.choice(['normal', 'uniform'])
                comp_params = {}
                if comp_type == 'normal':
                    mean = np.random.randn(dims) * (n / 8.0)
                    A = np.random.rand(dims, dims)
                    cov = np.dot(A, A.transpose()) + np.eye(dims) * 0.001
                    cov *= (1 + n / 40.0) * random.uniform(0.5, 1.5)
                    comp_params = {'mean': mean.tolist(), 'cov': cov.tolist()}
                elif comp_type == 'uniform':
                    width = (1 + n / 4.0) * random.uniform(0.5, 1.5)
                    center = random.uniform(-n / 8.0, n / 8.0)
                    comp_params = {'low': center - width / 2, 'high': center + width / 2}
                components.append((weights[i], comp_type, comp_params))
            dist_params = {'components': components}
        query_distribution = random.choice(['normal', 'uniform'])
        query_dist_params = None
        if query_distribution == 'normal':
            mean = np.random.randn(dims) * (n / 10.0)
            A = np.random.rand(dims, dims)
            cov = np.dot(A, A.transpose()) + np.eye(dims) * 0.001
            cov *= 1 + n / 50.0
            query_dist_params = {'mean': mean.tolist(), 'cov': cov.tolist()}
        elif query_distribution == 'uniform':
            width = 1 + n / 5.0
            center = random.uniform(-n / 10.0, n / 10.0)
            query_dist_params = {'low': center - width / 2, 'high': center + width / 2}
        logging.debug(f'Generating KDE problem with derived params: n={n}, seed={random_seed}, dims={dims}, num_points={num_points}, num_query={num_query_points}, kernel={kernel}, bw={bandwidth:.3f}, data_dist={data_distribution}')
        X = self._generate_data(data_distribution, num_points, dims, dist_params)
        X_q = self._generate_data(query_distribution, num_query_points, dims, query_dist_params)
        problem = {'data_points': X.tolist(), 'query_points': X_q.tolist(), 'kernel': kernel, 'bandwidth': bandwidth}
        if data_distribution == 'analytical_normal':
            mean = dist_params.get('mean', np.zeros(dims))
            cov = dist_params.get('cov', np.eye(dims))
            cov = np.array(cov)
            mean = np.array(mean)
            if len(mean) != dims:
                mean = np.zeros(dims)
            if cov.shape != (dims, dims):
                cov = np.eye(dims)
            try:
                multivariate_normal(mean=mean, cov=cov, allow_singular=True)
            except Exception as e:
                logging.warning(f'Could not create analytical normal PDF object: {e}')
                problem['data_distribution_type'] = 'normal'
        elif data_distribution == 'analytical_uniform':
            low = dist_params.get('low', 0.0)
            high = dist_params.get('high', 1.0)
            volume = (high - low) ** dims
            if volume <= 0:
                log_density_inside = -np.inf
            else:
                log_density_inside = -np.log(volume)

            def uniform_logpdf(x):
                x = np.asarray(x)
                in_bounds = np.all((x >= low) & (x <= high), axis=-1)
                return np.where(in_bounds, log_density_inside, -np.inf)
        logging.debug(f"Generated KDE problem: {num_points} pts, {num_query_points} query, {dims}D, kernel='{kernel}', bw={bandwidth:.3f}, data_dist='{data_distribution}'")
        return problem

    def solve(self, problem: dict[str, Any]) -> dict[str, Any]:
        try:
            X = np.array(problem['data_points'])
            X_q = np.array(problem['query_points'])
            kernel = problem['kernel']
            bandwidth = problem['bandwidth']
            if X.ndim != 2 or X_q.ndim != 2:
                raise ValueError('Data points or query points are not 2D arrays.')
            if X.shape[0] == 0:
                raise ValueError('No data points provided.')
            if X_q.shape[0] == 0:
                return {'log_density': []}
            if X.shape[1] != X_q.shape[1]:
                raise ValueError('Data points and query points have different dimensions.')
            if not isinstance(bandwidth, Real) or bandwidth <= 0:
                raise ValueError('Bandwidth must be positive.')
            bandwidth = float(bandwidth)
            if kernel not in self.available_kernels:
                raise ValueError(f'Unknown kernel: {kernel}')
            kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
            kde.fit(X)
            log_density = kde.score_samples(X_q)
            solution = {'log_density': log_density.tolist()}
            return solution
        except KeyError as e:
            logging.error(f'Missing key in problem dictionary: {e}')
            return {'error': f'Missing key: {e}'}
        except (ValueError, TypeError, NotFittedError, np.linalg.LinAlgError) as e:
            logging.error(f'Error during KDE computation: {e}')
            return {'error': f'Computation error: {e}'}
        except Exception as e:
            logging.error(f'An unexpected error occurred during solve: {e}', exc_info=True)
            return {'error': f'Unexpected error: {e}'}
