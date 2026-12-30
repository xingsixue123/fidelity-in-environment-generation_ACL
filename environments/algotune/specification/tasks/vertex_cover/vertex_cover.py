# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver
from tasklib.base import register_task, Task

@register_task('vertex_cover')
class VertexCover(Task):

    def __init__(self, **kwargs):
        """
        Initialize the VertexCover Task.

        Finds the minimum vertex cover given the adjacency matrix of a graph. Uses
        `pysat.solver`.

        First transfer the problem into a SAT problem and do binary search
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> list[list[int]]:
        """
        Generates a 2d list to represent the adjacency matrix of a graph


        :param n: Determine the number of nodes when constructing graph.
        :param random_seed: Seed for reproducibility.

        The total number of nodes will be 5*n, generating ER graph with edge density 0.5

        :return: A (5n x 5n) 2d-array with values taken from 0 / 1
        """
        random.seed(random_seed)
        prob = 0.5
        total_nodes = 5 * n
        adj_matrix = [[0 for _ in range(total_nodes)] for _ in range(total_nodes)]
        for i in range(total_nodes):
            for j in range(i + 1, total_nodes):
                if random.random() < prob:
                    adj_matrix[i][j] = 1
                    adj_matrix[j][i] = 1
        return adj_matrix

    def solve(self, problem: list[list[int]]) -> list[int]:
        """
        Solves the max independent set problem using pysat.solve.

        :param problem: a 2d-array (adj matrix)
        :return: A list indicating the selected nodes
        """

        def mis_to_sat(adj_matrix, k):
            n = len(adj_matrix)
            cnf = CNF()
            for i in range(n):
                for j in range(i + 1, n):
                    if adj_matrix[i][j] == 1:
                        cnf.append([i + 1, j + 1])
            atmost_k = CardEnc.atmost(lits=[i + 1 for i in range(n)], bound=k, encoding=EncType.seqcounter)
            cnf.extend(atmost_k.clauses)
            return cnf
        try:
            n = len(problem)
            cnf = mis_to_sat(problem, 0)
            with Solver(name='Minicard') as solver:
                solver.append_formula(cnf)
                sat = solver.solve()
                model = solver.get_model() if sat else None
                if model:
                    selected = [i for i in range(len(problem)) if model[i] > 0]
                    return selected
            left = 0
            selected = list(range(n))
            right = n
            while right > left:
                if right == left + 1:
                    return selected
                mid = (right + left) // 2
                cnf = mis_to_sat(problem, mid)
                with Solver(name='Minicard') as solver:
                    solver.append_formula(cnf)
                    sat = solver.solve()
                    model = solver.get_model() if sat else None
                    if model:
                        selected = [i for i in range(len(problem)) if model[i] > 0]
                        right = len(selected)
                    else:
                        left = mid
        except Exception as e:
            logging.error(f'Error: {e}')
            return list(range(len(problem)))
