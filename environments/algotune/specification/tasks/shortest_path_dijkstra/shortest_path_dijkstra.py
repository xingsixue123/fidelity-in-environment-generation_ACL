# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from typing import Any
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph
from tasklib.base import register_task, Task

@register_task('shortest_path_dijkstra')
class ShortestPathDijkstra(Task):

    def __init__(self, **kwargs):
        """
        Initialize the ShortestPathDijkstra task.
        Computes the all-pairs shortest paths in a weighted, undirected graph
        using Dijkstra's algorithm via `scipy.sparse.csgraph.shortest_path`.
        The graph is represented in Compressed Sparse Row (CSR) format.
        """
        super().__init__(**kwargs)
        self.method = 'D'
        self.directed = False

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, Any]:
        """
        Generates a weighted sparse graph for shortest path computation.
        Creates a random sparse graph with `n` nodes and a fixed density (e.g., 0.2).
        Weights are positive integers. The graph is ensured to be undirected by
        making it symmetric.
        :param n: The number of nodes in the graph.
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the problem with keys:
                 "data": List of non-zero edge weights.
                 "indices": List of column indices for corresponding data values.
                 "indptr": List of index pointers for CSR format.
                 "shape": Tuple (n, n) representing the graph dimensions.
        """
        logging.debug(f'Generating Shortest Path (Dijkstra) problem with n={n}, random_seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        rng = np.random.default_rng(random_seed)
        density = 0.2
        graph = scipy.sparse.random_array(shape=(n, n), density=density, format='coo', rng=rng, data_sampler=lambda size: rng.integers(1, 101, size=size))
        graph = graph.minimum(graph.T)
        graph.setdiag(0)
        graph_csr = graph.tocsr()
        problem = {'data': graph_csr.data.tolist(), 'indices': graph_csr.indices.tolist(), 'indptr': graph_csr.indptr.tolist(), 'shape': graph_csr.shape}
        logging.debug(f'Generated graph with {graph_csr.nnz} non-zero edges.')
        return problem

    def solve(self, problem: dict[str, Any]) -> dict[str, list[list[float]]]:
        """
        Solves the all-pairs shortest path problem using scipy.sparse.csgraph.shortest_path.
        :param problem: A dictionary representing the graph in CSR components.
        :return: A dictionary with key "distance_matrix":
                 "distance_matrix": The matrix of shortest path distances (list of lists).
                                     np.inf indicates no path.
        """
        try:
            graph_csr = scipy.sparse.csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
        except Exception as e:
            logging.error(f'Failed to reconstruct CSR matrix from problem data: {e}')
            return {'distance_matrix': []}
        try:
            dist_matrix = scipy.sparse.csgraph.shortest_path(csgraph=graph_csr, method=self.method, directed=self.directed)
        except Exception as e:
            logging.error(f'scipy.sparse.csgraph.shortest_path failed: {e}')
            return {'distance_matrix': []}
        dist_matrix_list = [[None if np.isinf(d) else d for d in row] for row in dist_matrix]
        solution = {'distance_matrix': dist_matrix_list}
        return solution
