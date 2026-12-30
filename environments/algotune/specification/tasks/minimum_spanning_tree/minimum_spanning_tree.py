# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from typing import Any
import networkx as nx
import numpy as np
from tasklib.base import register_task, Task

@register_task('minimum_spanning_tree')
class MinimumSpanningTree(Task):
    """
    Given an undirected weighted graph, find its Minimum Spanning Tree (MST).
    Uses networkx's built-in MST algorithm for reference.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, Any]:
        """
        Generate a random undirected graph with n nodes and random weighted edges.
        We'll pick edges with probability p, and each edge has a random weight.

        :param n: Number of nodes
        :param random_seed: For reproducibility
        :return: dict with 'num_nodes' and 'edges'
        """
        random.seed(random_seed)
        np.random.seed(random_seed)
        num_nodes = max(2, n)
        p = 0.3
        edges = []
        for u in range(num_nodes):
            for v in range(u + 1, num_nodes):
                if np.random.rand() < p:
                    w = round(np.random.uniform(0.1, 10.0), 3)
                    edges.append([u, v, w])
        if len(edges) < num_nodes - 1:
            edges = []
            for u in range(num_nodes - 1):
                w = round(np.random.uniform(0.1, 10.0), 3)
                edges.append([u, u + 1, w])
        return {'num_nodes': num_nodes, 'edges': edges}

    def solve(self, problem: dict[str, Any]) -> dict[str, list[list[float]]]:
        """
        Construct the graph in networkx, compute MST using minimum_spanning_edges,
        and return the MST edges sorted by (u, v).

        :param problem: dict with 'num_nodes', 'edges'
        :return: dict with 'mst_edges'
        """
        G = nx.Graph()
        num_nodes = problem['num_nodes']
        edges = problem['edges']
        G.add_nodes_from(range(num_nodes))
        for (u, v, w) in edges:
            G.add_edge(u, v, weight=w)
        mst_edges_data = list(nx.minimum_spanning_edges(G, data=True))
        mst_edges = []
        for (u, v, data) in mst_edges_data:
            if u > v:
                (u, v) = (v, u)
            mst_edges.append([u, v, data['weight']])
        mst_edges.sort(key=lambda x: (x[0], x[1]))
        return {'mst_edges': mst_edges}
