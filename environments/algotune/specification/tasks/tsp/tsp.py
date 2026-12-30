# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
from ortools.sat.python import cp_model
from tasklib.base import register_task, Task

@register_task('tsp')
class TravelingSalesman(Task):

    def __init__(self, **kwargs):
        """
        Initialize the Traveling Salesman Task.

        :param kwargs: Keyword arguments.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> list[list[int]]:
        """
        Generate a TSP instance with n cities.
        Produces a n x n distance matrix where each off-diagonal entry is:
          - A random integer distance [1..100].
        Diagonal entries (city to itself) are 0.

        :param n: Number of cities (must be ≥ 2).
        :param random_seed: Seed for reproducibility.
        :raises ValueError: If n < 2 (need at least 2 cities for a tour).
        :return: Distance matrix as a list of lists.
        """
        logging.debug(f'Starting generate_problem with n={n}, random_seed={random_seed}')
        n = max(2, n)
        random.seed(random_seed)
        distance_matrix = [[0] * n for _ in range(n)]
        logging.debug('Initialized distance matrix with zeros.')
        for i in range(n):
            for j in range(n):
                if i == j:
                    distance_matrix[i][j] = 0
                else:
                    distance_matrix[i][j] = random.randint(1, 100)
                    logging.debug(f'Set distance_matrix[{i}][{j}] = {distance_matrix[i][j]}')
        logging.debug(f'Generated distance matrix for n={n}')
        if n <= 10:
            logging.debug(f'Distance Matrix:\n{distance_matrix}')
        else:
            logging.debug('Distance Matrix generated (not displayed due to size).')
        return distance_matrix

    def solve(self, problem: list[list[int]]) -> list[int]:
        """
        Solve the TSP problem using CP-SAT solver.

        :param problem: Distance matrix as a list of lists.
        :return: A list representing the optimal tour, starting and ending at city 0.
        """
        n = len(problem)
        if n <= 1:
            return [0, 0]
        model = cp_model.CpModel()
        x = {(i, j): model.NewBoolVar(f'x[{i},{j}]') for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(u, v, var) for ((u, v), var) in x.items()])
        model.Minimize(sum((problem[i][j] * x[i, j] for i in range(n) for j in range(n) if i != j)))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = True
        status = solver.Solve(model)
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            path = []
            current_city = 0
            while len(path) < n:
                path.append(current_city)
                for next_city in range(n):
                    if current_city != next_city and solver.Value(x[current_city, next_city]) == 1:
                        current_city = next_city
                        break
            path.append(0)
            return path
        else:
            return []
