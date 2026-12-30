# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from typing import Any
import networkx as nx
import numpy as np
from tasklib.base import register_task, Task

def generate_rich_mcmf_graph(n_layers=5, width=3, capacity_range=(1, 20), cost_range=(1, 10), p_intra=0.2, p_skip=0.9, seed=None):
    if seed is not None:
        random.seed(seed)
    G = nx.DiGraph()

    def node_name(layer, w):
        return f'L{layer}_{w}'
    G.add_node('s')
    G.add_node('t')
    for layer in range(n_layers):
        for w in range(width):
            G.add_node(node_name(layer, w))
    for w in range(width):
        G.add_edge('s', node_name(0, w), capacity=random.randint(*capacity_range), cost=random.randint(*cost_range))
    for i in range(n_layers - 1):
        for u in range(width):
            for v in range(width):
                if random.random() < 0.7:
                    G.add_edge(node_name(i, u), node_name(i + 1, v), capacity=random.randint(*capacity_range), cost=random.randint(*cost_range))
    for i in range(n_layers):
        for u in range(width):
            for v in range(u + 1, width):
                if u != v and random.random() < p_intra:
                    G.add_edge(node_name(i, u), node_name(i, v), capacity=random.randint(*capacity_range), cost=random.randint(*cost_range))
    for i in range(n_layers):
        for j in range(i + 2, n_layers):
            for u in range(width):
                for v in range(width):
                    if random.random() < p_skip:
                        G.add_edge(node_name(i, u), node_name(j, v), capacity=random.randint(*capacity_range), cost=random.randint(*cost_range))
    for w in range(width):
        G.add_edge(node_name(n_layers - 1, w), 't', capacity=random.randint(*capacity_range), cost=random.randint(*cost_range))
    return G

def graph_to_mcmf_dict(G):
    node_list = sorted(G.nodes())
    node_to_idx = {node: i for (i, node) in enumerate(node_list)}
    n = len(node_list)
    capacity = [[0 for _ in range(n)] for _ in range(n)]
    cost = [[0 for _ in range(n)] for _ in range(n)]
    for (u, v, data) in G.edges(data=True):
        i = node_to_idx[u]
        j = node_to_idx[v]
        capacity[i][j] = data.get('capacity', 0)
        cost[i][j] = data.get('cost', 0)
    s = node_to_idx['s']
    t = node_to_idx['t']
    return {'capacity': capacity, 'cost': cost, 's': s, 't': t}

def dict_to_graph(data):
    capacity = data['capacity']
    cost = data['cost']
    s_idx = data['s']
    t_idx = data['t']
    n = len(capacity)
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if capacity[i][j] > 0:
                G.add_edge(i, j, capacity=capacity[i][j], cost=cost[i][j])
    return (G, s_idx, t_idx)

@register_task('max_flow_min_cost')
class MaxFlowMinCost(Task):

    def __init__(self, **kwargs):
        """
        Initialize the MaxFlowMinCost Task.

        Finds a maximum flow with minium cost in a directed graph G. Uses
        `networkx.max_flow_min_cost`.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, Any]:
        """
        Generates a 2d list to represent the max flow with min cost.


        :param n: The number of layers when constructing graph.
        :param random_seed: Seed for reproducibility.
        :return: A dictionary with 4 keys "cost" and "capacity"
                    that contains the cost and capacity of each edge,
                and "s" "t"
                    that determine the source and the sink.
                The cost and capacity are all non-negative and they are reprented by 2d array in Python. We require that if capacity[i][j] != 0, then capacity[j][i] must be 0.
                "cost" : n x n 2-d list (n is the number of node)
                "capacity" : n x n 2-d list (n is the number of node)
                "s" : int, the source
                "t" : int, the sink
        """
        logging.debug(f'Generating Max Flow Min Cost problem with n={n}, random_seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        G = generate_rich_mcmf_graph(n_layers=n, seed=random_seed)
        mcmf_dict = graph_to_mcmf_dict(G)
        return mcmf_dict

    def solve(self, problem: dict[str, Any]) -> list[list[Any]]:
        """
        Solves the minimum weight assignment problem using scipy.sparse.csgraph.

        :param problem: A dictionary representing the max flow min cost.
        :return: A 2-d list containing the flow for each edge (adjacency matrix format).
        """
        try:
            n = len(problem['capacity'])
            (G, s, t) = dict_to_graph(problem)
            mincostFlow = nx.max_flow_min_cost(G, s, t)
            solution = [[0 for _ in range(n)] for _ in range(n)]
            for i in range(n):
                if i not in mincostFlow:
                    continue
                for j in range(n):
                    if j not in mincostFlow[i]:
                        continue
                    solution[i][j] = mincostFlow[i][j]
        except Exception as e:
            logging.error(f'Error: {e}')
            return [[0 for _ in range(n)] for _ in range(n)]
        return solution
