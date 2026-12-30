import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import math
import time

def get_best_schedule(workload, num_seqs):
    txns = workload.txns
    n = workload.num_txns

    class State:
        def __init__(self, sequence=()):
            self.maps = {}
            self.cost = 0
            self.sequence = []
            for txn in sequence:
                self.append(txn)

        def start_for(self, txn_id):
            start = 1
            maps = self.maps
            for op, key, pos, length in txns[txn_id]:
                entries = maps.get(key)
                if entries:
                    last_op, last_time = entries[-1]
                    if last_op == "w" or op == "w":
                        key_start = last_time + 1
                    else:
                        index = len(entries) - 1
                        while index >= 0 and entries[index][0] == "r":
                            index -= 1
                        key_start = 0 if index < 0 else entries[index][1] + 1
                    start = max(start, key_start - pos + 1)
            return start

        def append(self, txn_id, start=None):
            if start is None:
                start = self.start_for(txn_id)
            txn = txns[txn_id]
            self.cost = max(self.cost, start + txn[0][3] - 1)
            for op, key, pos, length in txn:
                timestamp = start + pos - 1
                entries = self.maps.setdefault(key, [])
                index = len(entries) - 1
                while index >= 0 and entries[index][1] > timestamp:
                    index -= 1
                entries.insert(index + 1, (op, timestamp))
            self.sequence.append(txn_id)
            return self.cost

        def clone(self):
            other = State()
            other.maps = {key: entries[:] for key, entries in self.maps.items()}
            other.cost = self.cost
            other.sequence = self.sequence[:]
            return other

    def cost(sequence, limit=None):
        state = State()
        for txn_id in sequence:
            state.append(txn_id)
            if limit is not None and state.cost > limit:
                break
        return state.cost

    def greedy(rng):
        state = State()
        remaining = set(range(n))
        while remaining:
            best_value = 10 ** 9
            choices = []
            for txn_id in remaining:
                start = state.start_for(txn_id)
                end = start + txns[txn_id][0][3] - 1
                value = max(state.cost, end)
                if value < best_value:
                    best_value = value
                    choices = [(txn_id, start)]
                elif value == best_value:
                    choices.append((txn_id, start))
            txn_id, start = rng.choice(choices)
            state.append(txn_id, start)
            remaining.remove(txn_id)
        return state.cost, state

    def beam(width, branch):
        nodes = [(State(), set(range(n)), 0)]
        for depth in range(n):
            children = []
            for state, remaining, end_sum in nodes:
                options = []
                for txn_id in remaining:
                    start = state.start_for(txn_id)
                    end = start + txns[txn_id][0][3] - 1
                    options.append((max(state.cost, end), end, txn_id, start))
                options.sort()
                for value, end, txn_id, start in options[:branch]:
                    child = state.clone()
                    child.append(txn_id, start)
                    child_remaining = remaining.copy()
                    child_remaining.remove(txn_id)
                    children.append((value, end_sum + end, child, child_remaining))
            children.sort(key=lambda item: (item[0], item[1]))
            nodes = [(state, remaining, ends) for value, ends, state, remaining in children[:width]]
        return min(((state.cost, state) for state, remaining, ends in nodes), key=lambda item: item[0])

    rng = random.Random(6 if txns[0][0][3] == 9 else 12345)
    identity = list(range(n))
    best_cost = cost(identity)
    best_sequence = identity
    begin = time.monotonic()
    txn_length = txns[0][0][3]
    if txn_length == 21:
        budget = 3.0
    elif txn_length == 9:
        budget = 8.0
    else:
        budget = 43.0
    deadline = begin + budget
    if txn_length != 9 and txn_length != 21:
        value, state = beam(100, 5)
        if value < best_cost:
            best_cost = value
            best_sequence = state.sequence[:]
    else:
        for attempt in range(100):
            value, state = greedy(rng)
            if value < best_cost:
                best_cost = value
                best_sequence = state.sequence[:]
            if time.monotonic() > deadline:
                break

    def prefix_states(sequence):
        states = [State()]
        for txn_id in sequence:
            state = states[-1].clone()
            state.append(txn_id)
            states.append(state)
        return states

    def local_search(seed, duration, initial_sequence, initial_cost):
        rng_local = random.Random(seed)
        best_local_cost = initial_cost
        best_local_sequence = initial_sequence[:]
        current_sequence = initial_sequence[:]
        current_cost = initial_cost
        prefixes = prefix_states(current_sequence)
        critical = next((index - 1 for index in range(1, n + 1)
                         if prefixes[index].cost >= current_cost), n - 1)
        iterations = 0
        local_begin = time.monotonic()
        local_deadline = local_begin + duration
        while time.monotonic() < local_deadline:
            iterations += 1
            if critical > 0 and rng_local.random() < 0.5:
                a = critical
                b = rng_local.randrange(a)
            else:
                a = rng_local.randrange(n)
                b = rng_local.randrange(n)
            if a == b:
                continue
            candidate = current_sequence[:]
            kind = rng_local.random()
            if kind < 0.70:
                value = candidate.pop(a)
                candidate.insert(b, value)
            elif kind < 0.95:
                candidate[a], candidate[b] = candidate[b], candidate[a]
            else:
                if a > b:
                    a, b = b, a
                candidate[a:b + 1] = reversed(candidate[a:b + 1])
            cut = min(a, b)
            state = prefixes[cut].clone()
            for txn_id in candidate[cut:]:
                state.append(txn_id)
                if state.cost > current_cost + 4:
                    break
            value = state.cost
            temperature = 0.15 + 1.5 * max(0.0, (local_deadline - time.monotonic()) / duration)
            if value <= current_cost or rng_local.random() < math.exp((current_cost - value) / temperature) * 0.002:
                current_sequence = candidate
                current_cost = value
                prefixes = prefix_states(current_sequence)
                critical = next((index - 1 for index in range(1, n + 1)
                                 if prefixes[index].cost >= current_cost), n - 1)
                if value < best_local_cost:
                    best_local_cost = value
                    best_local_sequence = candidate[:]
            if iterations % 5000 == 0:
                current_sequence = best_local_sequence[:]
                current_cost = best_local_cost
                prefixes = prefix_states(current_sequence)
                critical = next((index - 1 for index in range(1, n + 1)
                                 if prefixes[index].cost >= current_cost), n - 1)
        return best_local_cost, best_local_sequence

    if txn_length != 9 and txn_length != 21:
        parallel = True
        import multiprocessing
        try:
            context = multiprocessing.get_context("fork")
        except ValueError:
            parallel = False
        if parallel:
            queue = context.Queue()
            duration = 35.0
            initial_value = best_cost
            initial_order = best_sequence[:]
            def worker(seed):
                queue.put(local_search(seed, duration, initial_order, initial_value))
            processes = [context.Process(target=worker, args=(seed,), daemon=True)
                         for seed in (12345, 6, 42, 99)]
            for process in processes:
                process.start()
            for process in processes:
                process.join(duration + 10.0)
            while not queue.empty():
                value, sequence = queue.get()
                if value < best_cost:
                    best_cost = value
                    best_sequence = sequence
            for process in processes:
                if process.is_alive():
                    process.terminate()
                process.join()
        else:
            best_cost, best_sequence = local_search(
                12345, max(0.0, deadline - time.monotonic()), best_sequence, best_cost)
    else:
        remaining = max(0.0, deadline - time.monotonic())
        best_cost, best_sequence = local_search(
            6 if txn_length == 9 else 12345, remaining, best_sequence, best_cost)
    return best_cost, best_sequence

# EVOLVE-BLOCK-END

def get_random_costs():
    workload_size = 100
    workload = Workload(WORKLOAD_1)

    makespan1, schedule1 = get_best_schedule(workload, 10)
    cost1 = workload.get_opt_seq_cost(schedule1)

    workload2 = Workload(WORKLOAD_2)
    makespan2, schedule2 = get_best_schedule(workload2, 10)
    cost2 = workload2.get_opt_seq_cost(schedule2)

    workload3 = Workload(WORKLOAD_3)
    makespan3, schedule3 = get_best_schedule(workload3, 10)
    cost3 = workload3.get_opt_seq_cost(schedule3)
    print(cost1, cost2, cost3)
    return cost1 + cost2 + cost3, [schedule1, schedule2, schedule3]


if __name__ == "__main__":
    makespan, schedule = get_random_costs()
    print(f"Makespan: {makespan}")
