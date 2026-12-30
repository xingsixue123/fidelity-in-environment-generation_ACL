"""Minimal base class: only what the task files use (register_task, Task with generate_problem/solve/is_solution and the
__init__ attributes)."""
import logging

TASK_REGISTRY = {}


def register_task(name: str):
    def decorator(cls):
        TASK_REGISTRY.setdefault(name, cls)
        return cls
    return decorator


class Task:
    def generate_problem(self, n: int, random_seed: int = 1):
        raise NotImplementedError

    def solve(self, problem):
        raise NotImplementedError

    def is_solution(self, problem, solution) -> bool:
        raise NotImplementedError

    def __init__(self, n=None, dataset_size=None, target_time_ms=None, data_dir=None, **kwargs):
        self.task_name = self.__class__.__name__
        self.k = None
        self.oracle = self.solve
        self.n = n
        self.dataset_size = dataset_size
        self.target_time_ms = target_time_ms
        self.data_dir = data_dir
        self._estimated_oracle_time_s = None
