# Transaction Scheduling: Minimize Makespan

You are an expert in database transaction optimization. Only change code within
EVOLVE-BLOCK-START and EVOLVE-BLOCK-END.

Improve the get_best_schedule function to find better schedules for transactional
workloads made up of read and write operations to data items. There are conflicts
between transactions on shared items — reducing the delay of these conflicts leads
to schedules with lower makespan.

Problem specifics:
- Input: JSON workload with transactions like "txn0":"w-17 r-5 w-3 r-4 r-54"
- Operations: each transaction is a sequence of read (r-{key}) and write (w-{key}) ops
- Conflicts: read-write and write-write conflicts on the same key create dependencies
- Goal: find transaction ordering that minimizes total makespan

The program file `initial_program.py` has this structure:

    # EVOLVE-BLOCK-START
    def get_best_schedule(workload, num_seqs):
        # Returns (makespan, schedule) — improve this function
    # EVOLVE-BLOCK-END

    def get_random_costs():
        # Calls get_best_schedule on 3 workloads — DO NOT MODIFY
        return total_makespan, [schedule1, schedule2, schedule3]

Score: 1,000,000 / (1 + total_makespan) — lower total makespan gives higher score.

The evaluation runs the candidate program's get_random_costs() under a 600-second limit.


The files of the task:

=== initial_program.py ===
```python
import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    """
    Get optimal schedule using greedy cost sampling strategy.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    def get_greedy_cost_sampled(num_samples, sample_rate):
        # greedy with random starting point
        start_txn = random.randint(0, workload.num_txns - 1)
        txn_seq = [start_txn]
        remaining_txns = [x for x in range(0, workload.num_txns)]
        remaining_txns.remove(start_txn)
        running_cost = workload.txns[start_txn][0][3]
        # min_costs = []
        # key_map, total_cost = workload.get_incremental_seq_cost(start_txn, {}, 0)
        for i in range(0, workload.num_txns - 1):
            min_cost = 100000 # MAX
            min_relative_cost = 10
            min_txn = -1
            # min_index = 0
            holdout_txns = []
            done = False
            key_maps = []

            sample = random.random()
            if sample > sample_rate:
                idx = random.randint(0, len(remaining_txns) - 1)
                t = remaining_txns[idx]
                txn_seq.append(t)
                remaining_txns.pop(idx)
                continue

            for j in range(0, num_samples):
                idx = 0
                if len(remaining_txns) > 1:
                    idx = random.randint(0, len(remaining_txns) - 1)
                else:
                    done = True
                t = remaining_txns[idx]
                holdout_txns.append(remaining_txns.pop(idx))
                if workload.debug:
                    print(remaining_txns, holdout_txns)
                txn_len = workload.txns[t][0][3]
                test_seq = txn_seq.copy()
                test_seq.append(t)
                cost = 0
                cost = workload.get_opt_seq_cost(test_seq)
                if cost < min_cost:
                # if relative_cost < min_relative_cost:
                    min_cost = cost
                    min_txn = t
                    # min_relative_cost = relative_cost
                    # min_index = j
                if done:
                    break
            assert(min_txn != -1)
            running_cost = min_cost
            txn_seq.append(min_txn)
            holdout_txns.remove(min_txn)
            remaining_txns.extend(holdout_txns)

            if workload.debug:
                print("min: ", min_txn, remaining_txns, holdout_txns, txn_seq)
        if workload.debug:
            print(txn_seq)
            print(len(set(txn_seq)))
        assert len(set(txn_seq)) == workload.num_txns
        # print(txn_seq)

        overall_cost = workload.get_opt_seq_cost(txn_seq)

        return overall_cost, txn_seq

    return get_greedy_cost_sampled(10, 1.0)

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

```

=== txn_simulator.py ===
```python
import collections
import json
import numpy as np


class Workload:
    """
    Constructor for taking in transactions and representing them as (read/write, key, position, txn_len)
    """
    def __init__(self, workload_json, debug=False, verify=False):
        self.workload = list(json.loads(workload_json).values())
        self.num_txns = len(self.workload)
        self.debug = debug
        self.verify = verify
        self.txns = []  # list of txns (list of ops)
        self.only_hot_keys = False  # True#
        self.hot_keys_thres = 100
        self.hot_keys = set()
        self.hot_keys_map = {}
        self.sorted_len = None
        self.median_len = 0
        self.conflict_blocks = []
        self.conflict_blocks_map = {}
        self.m = 0

        self.get_txns()

        # get transactions from json and represent hot keys as (r/w, key, position, txn_len)

    def get_txns(self):
        """
        Loads transactions from json and represents them as (read/write, key, position, txn_len)
        """
        key_freqs = {}
        len_map = {}
        lens = []
        for txn in self.workload:  # .values()
            txn_ops = []
            ops = txn.split(" ")
            txn_len = len(ops)
            skip_txn = False
            count = 0
            tmp1 = None
            tmp2 = None
            tmp3 = None
            # ops_map = {}
            # all_ops = []
            for i in range(len(ops)):
                op = ops[i]
                if op != "*":
                    vals = op.split("-")
                    if len(vals) != 2:
                        print(op, vals)
                    assert len(vals) == 2
                    # if i == 0 and int(vals[1]) > 500:
                    #     skip_txn = True
                    #     break
                    if self.only_hot_keys and int(vals[1]) > self.hot_keys_thres:
                        tmp1 = vals[0]
                        tmp2 = vals[1]
                        tmp3 = i + 1
                        continue
                    else:
                        count += 1
                    # sorted reads
                    # if vals[0] == 'r' and vals[1] not in ops_map:
                    #     ops_map[vals[1]] = (vals[0], vals[1], i+1, len(ops))
                    # else:
                    #     all_ops.append((vals[0], vals[1], i+1, len(ops)))
                    txn_ops.append((vals[0], vals[1], i + 1, len(ops)))
                    if vals[1] not in key_freqs:
                        key_freqs[vals[1]] = 1
                    else:
                        key_freqs[vals[1]] += 1
                    if len(ops) not in len_map:
                        len_map[len(ops)] = 1
                    else:
                        len_map[len(ops)] += 1
                    lens.append(len(ops))
            # sorted_keys = collections.OrderedDict(sorted(ops_map.items()))
            # txn_ops = list(sorted_keys.values()) + all_ops
            # assert len(txn_ops) == len(ops)
            # print(sorted_keys, txn_ops)
            if count == 0 and self.only_hot_keys:
                txn_ops.append((tmp1, tmp2, tmp3, len(ops)))
            # if skip_txn:
            #     continue
            self.txns.append(txn_ops)
        if self.debug:
            print(self.txns)
        self.num_txns = len(self.txns)

    # make sure key_map is roughly in order per key
    def insert_key_map(self, key, key_map, op_type, key_start, key_end, txn_id):
        index = len(key_map[key]) - 1
        for op in key_map[key]:
            (_, s, e, _) = key_map[key][index]
            if e <= key_end:
                if s <= key_start:  # e <= key_start or
                    index += 1
                    break
            elif s <= key_start:
                index += 1
                break
            index -= 1
        if index == -1:
            (_, s, e, _) = key_map[key][0]
            if key_end < e and key_start < s:
                key_map[key].insert(0, (op_type, key_start, key_end, txn_id))
            else:
                key_map[key].append((op_type, key_start, key_end, txn_id))
        else:
            key_map[key].insert(index, (op_type, key_start, key_end, txn_id))
        if self.debug:
            print("insert: ", index, key, key_start, key_end, key_map[key])

    # get the index of the first in a consecutive seq. of reads
    def find_earliest_read(self, key, key_map, txn_id):
        # must use latest read if part of same txn
        if key_map[key][-1][3] == txn_id:  # as we're adding to key_map
            print("TXN_ID")
            return key_map[key][-1][1]
        else:
            if self.debug:
                print(key, key_map[key], txn_id)
            index = len(key_map[key]) - 1
            while key_map[key][index][0] == "r":
                if index == -1:
                    break
                index -= 1
        if self.debug:
            print("index: ", index)
        if index == -1:  # can be first read
            index = 0
        else:
            index = key_map[key][index][2] + 1  # after first write found
        return index

    def get_opt_seq_cost(self, txn_seq):
        """
        Gets the makespan of a given sequence of transactions

        Returns
            Value representing the makespan (time to execute given schedule)
        """
        if self.debug:
            print("seq: ", txn_seq)
        key_map = {}  # <key, [(r/w, lock_start, lock_end, txn_id)]>
        prev_txn = txn_seq[0]
        total_cost = 0
        txn_id = 0
        cost_map = {}
        for i in range(len(txn_seq)):
            time = i
            txn = self.txns[txn_seq[i]]
            txn_start = 1
            txn_total_len = 0
            max_release = 0
            cost = 0
            for j in range(len(txn)):
                (op_type, key, pos, txn_len) = txn[j]
                if key in key_map:
                    key_start = 0
                    if key_map[key][-1][0] == "w" or op_type == "w":
                        key_start = (
                            key_map[key][-1][2] + 1
                        )  # get end time of latest lock end
                    else:
                        key_start = self.find_earliest_read(key, key_map, txn_id)
                        # key_start = key_map[key][-1][1] #pos # read locks shared
                    txn_start = max(
                        txn_start, key_start - pos + 1
                    )  # place txn start behind conflicting locks
                    if self.debug:
                        print(key, key_start, pos, txn_start)
                    max_release = max(
                        max_release, key_start - 1
                    )  # latest release of all locks
                txn_total_len = txn_len
            txn_end = txn_start + txn_total_len - 1
            cost = txn_end - total_cost  # max_release
            # if max_release == 0:
            if (
                txn_end <= total_cost
            ):  # in some cases, later txn in seq can finish first
                cost = 0
            # else:
            #     cost = txn_end - total_cost
            if cost in cost_map:
                cost_map[cost] += 1
            else:
                cost_map[cost] = 1
            total_cost += cost
            if self.debug:
                print(txn, txn_start, txn_end, max_release, cost, total_cost)

            curr_txn = txn_seq[i]
            prev_txn = curr_txn
            if self.debug:
                print(txn_start, txn_end, max_release, cost)

            for j in range(len(txn)):
                (op_type, key, pos, txn_len) = txn[j]
                key_start = txn_start + pos - 1
                if key in key_map:
                    if key_map[key][-1][0] == "w" or op_type == "w":
                        self.insert_key_map(
                            key, key_map, op_type, key_start, key_start, txn_id
                        )
                        # key_map[key].append((op_type, key_start, key_start, txn_id))
                    else:
                        self.insert_key_map(
                            key, key_map, op_type, key_start, key_start, txn_id
                        )
                        # key_map[key].append((op_type, key_start, key_start, txn_id))
                else:
                    key_map[key] = [(op_type, key_start, key_start, txn_id)]
            if self.debug:
                print(key_map)
            txn_id += 1
        if self.debug:
            print(total_cost)

        # print(key_map)
        od = collections.OrderedDict(sorted(cost_map.items()))
        # print(od.keys())
        # print(od.values())
        return total_cost


```

=== workloads.py ===
```python
"""
Workload data for scheduling experiments.

This module contains predefined workload configurations used for testing
transaction scheduling algorithms.
"""

WORKLOAD_1 = '{"txn0":"w-17 r-5 w-3 r-4 r-54 r-14 w-6 r-11 w-22 r-7 w-1 w-8 w-9 w-27 r-2 r-25", "txn1":"r-17 r-280 r-38 r-3 r-4 r-5 w-10 w-195 r-6 w-18 w-7 r-1 r-8 r-9 r-2 w-21", "txn2":"r-5 r-3 w-4 w-14 r-10 w-38 w-6 r-11 r-7 r-1 w-30 r-8 r-9 r-12 w-2 r-15", "txn3":"w-17 w-4 r-3 r-5 r-14 w-6 w-80 r-11 r-16 r-1 w-19 r-9 w-12 w-2 w-73 w-15", "txn4":"w-45 w-4 r-3 w-5 w-6 w-201 w-781 w-20 w-253 r-1 r-65 r-30 w-8 w-23 r-12 w-2", "txn5":"w-45 r-5 w-3 r-4 w-14 r-199 r-6 w-11 r-16 w-7 w-1 w-8 r-12 r-2 r-21 w-15", "txn6":"r-5 w-3 w-10 w-2 w-6 w-11 w-16 r-53 w-22 w-7 w-1 r-8 r-12 r-4 w-13 r-32", "txn7":"w-17 r-21 w-4 r-3 w-5 w-10 w-101 w-6 w-16 r-50 r-1 w-8 r-13 w-2 w-28 r-15", "txn8":"w-4 w-3 r-5 w-14 w-10 w-19 w-6 r-11 r-18 w-67 r-7 r-1 r-8 r-13 r-2 w-27", "txn9":"w-17 r-5 r-3 r-4 r-6 w-47 w-11 w-7 w-20 w-1 w-50 w-9 w-13 w-2 w-248 r-15", "txn10":"w-35 r-5 r-3 w-4 w-6 w-11 w-16 w-542 w-7 r-1 w-36 w-8 r-13 w-2 w-69 r-15", "txn11":"w-9 w-17 r-4 w-3 w-14 w-10 w-6 r-131 r-16 r-7 w-942 w-1 w-50 w-8 r-23 r-2", "txn12":"r-29 r-21 w-4 w-5 r-3 w-10 w-19 r-6 w-7 r-20 r-1 r-8 w-9 w-12 r-2 w-13", "txn13":"r-35 r-5 w-3 w-4 r-10 r-143 w-6 w-18 w-7 w-1 w-8 w-9 r-12 w-2 r-25 r-254", "txn14":"r-17 r-4 r-3 w-55 r-5 r-10 w-6 r-11 w-16 r-7 w-60 w-1 r-9 w-13 r-2 r-32", "txn15":"r-4 r-3 w-183 w-26 w-6 w-47 w-11 r-486 w-7 r-1 w-8 w-9 w-13 w-2 w-12 r-15", "txn16":"r-17 w-4 w-3 r-5 r-76 w-10 r-6 w-11 w-22 w-7 w-1 w-8 r-49 w-27 w-2 r-21", "txn17":"r-41 w-34 w-4 r-3 r-5 w-14 r-10 w-48 w-6 w-7 w-1 w-23 w-12 r-2 r-27 r-25", "txn18":"w-17 w-4 w-3 w-5 w-14 w-10 r-1173 w-6 w-23 w-28 w-7 w-1 w-19 r-9 w-2 r-206", "txn19":"w-4 w-3 r-5 r-352 r-6 r-11 r-23 w-22 w-7 w-1 r-8 r-9 w-41 r-2 w-12 r-171", "txn20":"r-21 r-4 r-3 r-26 w-10 r-6 r-11 r-22 w-7 w-60 r-1 r-9 r-2 r-102 r-32 r-15", "txn21":"r-17 w-4 w-3 w-5 r-14 r-12 w-11 r-7 r-1 r-74 r-36 w-19 w-9 w-13 w-2 w-21", "txn22":"w-63 r-4 w-3 r-5 w-38 r-10 r-6 w-11 w-16 w-7 r-1 r-8 w-13 r-2 w-21 w-15", "txn23":"w-5 w-4 w-3 w-10 r-94 w-11 w-18 r-39 r-7 r-61 r-1 r-9 r-13 r-2 w-21 r-15", "txn24":"w-4 w-3 r-5 r-10 w-6 w-11 r-16 w-53 r-7 r-50 w-1 r-61 r-8 w-12 w-2 w-13", "txn25":"r-21 w-4 w-3 w-14 w-6 w-16 r-33 w-7 w-1 r-30 w-19 w-9 w-12 r-2 w-28 r-8", "txn26":"r-4 w-3 w-5 w-10 w-6 w-11 r-16 w-1289 r-331 w-71 w-7 r-1 w-8 w-9 w-13 w-2", "txn27":"r-34 r-4 r-3 w-5 w-14 w-76 w-10 r-6 r-11 r-53 w-7 r-1 r-13 w-2 w-25 w-15", "txn28":"r-29 r-4 w-3 w-5 w-10 r-6 w-11 r-16 w-61 r-20 r-1 r-8 w-9 r-13 r-2 r-27", "txn29":"r-2041 w-5 r-3 r-4 r-5270 r-10 r-14 w-6 r-11 w-87 r-1 r-8 w-9 w-12 r-2 w-13", "txn30":"w-45 r-5 r-4 w-3 r-51 w-10 w-6 r-16 r-7 r-1 r-30 w-8 r-9 w-12 w-2 w-28", "txn31":"r-34 w-4 w-232 r-3 w-14 w-5 w-54 w-6 r-25 w-7 r-20 r-1 r-49 w-13 w-2 r-32", "txn32":"r-5 r-3 w-14 r-10 w-58 w-109 r-2 r-11 w-204 r-7 w-1 r-30 r-37 r-8 w-4 r-565", "txn33":"w-17 w-5 w-4 r-3 r-26 w-10 w-6 w-24 w-438 w-7 w-1 r-8 r-9 r-2 w-25 w-15", "txn34":"w-72 w-4 r-3 w-5 w-52 w-10 w-96 w-1072 r-6 r-14 w-31 r-1 w-8 r-23 r-12 r-2", "txn35":"r-34 w-4 w-3 r-5 w-14 w-10 r-6 w-11 r-7 r-1 w-42 r-8 w-128 r-2 r-69 w-15", "txn36":"r-17 w-4 w-3 w-76 r-5 r-10 r-32 r-14 r-164 r-11 w-7 r-1 w-23 w-12 w-2 r-25", "txn37":"w-45 r-17 w-4 r-3 w-5 r-89 r-14 w-6 r-11 w-16 w-7 w-1 w-43 w-8 w-9 r-2", "txn38":"r-126 r-17 r-4 r-3 r-14 r-195 w-6 w-82 r-7 w-1 r-1529 w-8 w-9 w-13 w-2 w-15", "txn39":"w-623 r-4 w-3 w-5 w-10 r-6 w-11 r-7 r-31 w-1 w-36 r-8 w-12 r-2 r-69 w-15", "txn40":"r-5 r-4 r-3 w-6 r-197 r-16 r-18 w-25 w-7 w-65 r-1 r-8 w-23 w-2 r-32 r-15", "txn41":"w-5 w-3 r-4 r-14 w-10 w-19 r-6 w-23 w-7 w-31 r-1 w-8 r-9 r-12 w-2 w-21", "txn42":"r-21 r-72 r-5 r-3 w-4 w-6 r-47 w-142 r-50 w-1 r-8 w-9 w-41 r-2 w-13 r-25", "txn43":"r-17 w-4 r-3 r-5 w-10 w-108 r-6 r-11 w-22 w-7 w-1 w-8 w-9 w-12 r-2 w-28", "txn44":"w-34 w-4 w-3 r-5 r-54 r-10 r-23 w-16 w-7 r-1 w-36 w-177 r-8 r-9 w-42 w-2", "txn45":"w-5 w-3 w-4 w-38 r-10 w-16 r-49 r-20 w-7 w-1 r-66 r-36 w-8 r-9 w-2 r-21", "txn46":"w-112 w-17 w-4 r-3 w-5 r-38 r-10 r-6 r-7 w-1 w-77 w-8 w-9 r-13 w-2 r-21", "txn47":"w-265 r-534 w-4 r-3 w-5 w-10 r-6 r-11 w-16 r-1 w-8 w-9 w-13 r-2 r-12 w-15", "txn48":"r-4 r-5 r-3 r-26 w-6 w-11 w-7 r-20 r-1 w-156 w-8 w-9 r-12 r-2 r-25 w-15", "txn49":"w-17 w-5 w-3 w-4 w-134 w-10 r-6 r-22 w-7 w-1 r-37 w-8 r-27 w-2 w-32 w-15", "txn50":"w-29 w-35 r-5 w-3 w-14 w-10 w-6 r-2 w-18 r-33 w-7 r-20 w-1 w-13 w-4 w-12", "txn51":"r-5 w-3 w-4 w-81 r-6 w-11 w-16 w-7 w-20 w-1 r-8 r-19 w-9 w-2 w-21 r-15", "txn52":"r-17 w-4 w-3 w-5 w-100 r-26 r-6 r-22 w-44 w-33 w-7 w-1 w-66 w-8 w-9 r-2", "txn53":"r-72 r-5 w-3 w-4 w-14 w-19 w-6 r-39 r-28 w-7 w-1 r-8 w-41 w-2 r-12 w-15", "txn54":"w-4 r-3 w-76 r-5 w-12 w-6 r-11 w-7 w-1 w-30 r-8 w-9 w-13 w-2 r-21 w-203", "txn55":"w-4 w-3 w-5 w-14 r-10 r-6 w-7 w-31 w-1 w-8 r-9 r-13 r-2 r-819 r-56 w-15", "txn56":"w-35 w-4 w-3 r-5 w-6 w-143 r-18 r-22 r-59 r-7 w-67 w-1 w-57 r-9 w-2 r-8", "txn57":"r-4 w-3 r-5 r-10 r-19 r-11 w-46 w-20 w-7 r-1 r-117 r-36 w-8 w-9 r-13 r-2", "txn58":"w-17 r-48 r-4 w-3 r-5 w-139 r-10 r-410 r-6 w-11 w-16 w-1 w-8 w-2 r-28 r-103", "txn59":"w-5 w-3 r-4 w-38 r-56 w-14 r-18 w-39 r-7 w-50 w-1 r-8 r-13 r-2 w-148 w-1520", "txn60":"r-17 r-5 w-3 r-4 w-14 w-81 w-375 w-6 r-11 r-18 r-1 w-8 w-9 r-12 w-2 w-13", "txn61":"w-17 w-34 w-4 w-3 r-5 r-14 r-10 r-19 w-6 r-11 w-18 w-16 w-1 w-8 r-2 r-15", "txn62":"r-17 r-4 w-3 r-5 r-83 r-10 r-19 w-6 w-11 w-1 w-30 w-8 w-13 w-2 w-28 w-25", "txn63":"w-5 w-3 w-4 r-14 r-10 w-278 r-6 r-16 r-7 r-1 r-81 w-9 w-12 w-2 w-13 r-8", "txn64":"w-35 w-21 w-5 w-3 r-4 w-34 w-18 r-7 r-31 w-1 r-8 r-9 r-12 w-2 w-13 r-15", "txn65":"w-4 w-3 w-13 w-14 r-10 r-6 r-23 w-18 r-7 w-1 r-30 r-8 w-9 r-27 r-2 w-12", "txn66":"r-15 w-4 w-3 r-5 w-38 w-48 r-10 w-6 r-20 w-1 w-66 r-24 w-9 w-13 r-2 w-8", "txn67":"r-5 r-3 r-6 w-2 w-11 w-18 r-46 r-7 r-1 r-30 w-3031 r-24 w-9 w-12 w-4 w-28", "txn68":"r-84 w-4 r-3 w-52 w-145 r-6 w-47 w-46 r-7 r-65 r-1 w-376 w-24 w-13 w-2 r-15", "txn69":"w-4 w-3 r-5 w-10 r-6 w-11 w-18 w-39 w-16 r-20 w-7 w-1 r-77 w-8 w-9 r-2", "txn70":"r-4 w-3 r-5 r-26 w-79 r-6 w-11 w-53 w-16 r-7 w-211 r-1 w-24 w-9 r-13 w-2", "txn71":"w-17 w-4 w-3 w-5 w-14 w-10 r-6 r-11 w-7 r-20 r-1 w-19 r-9 w-12 r-2 w-8", "txn72":"r-4 r-3 w-5 r-52 w-10 w-48 r-14 r-6 w-23 w-11 w-7 w-1 w-8 w-9 r-13 r-2", "txn73":"w-34 r-4 w-3 w-5 w-14 r-10 w-39 r-33 r-7 w-156 r-1 w-8 r-9 w-13 w-2 w-119", "txn74":"w-29 w-84 r-5 r-3 r-4 r-10 w-6 w-11 w-33 w-7 r-1 r-42 r-23 w-55 r-2 r-25", "txn75":"w-98 w-4 w-3 w-5 r-10 r-278 w-6 r-68 r-18 r-33 w-7 r-1 w-9 w-12 r-2 w-25", "txn76":"r-17 r-5 w-3 r-4 r-26 w-6 r-11 w-71 w-7 w-50 w-1 r-8 r-9 w-13 w-2 r-15", "txn77":"r-5 w-3 r-48 w-14 w-6 w-2 w-23 r-28 w-7 w-31 w-1 w-36 w-9 w-4 r-21 w-25", "txn78":"w-343 r-72 w-17 w-5 r-3 w-4 r-189 r-51 w-11 w-33 r-7 r-1 w-8 r-9 r-2 r-28", "txn79":"r-112 r-34 w-4 w-3 w-5 w-10 r-6 r-25 r-7 w-1 w-8 w-9 w-13 w-2 r-21 r-32", "txn80":"r-4 r-3 r-5 w-10 r-6 w-11 r-18 w-33 w-7 r-31 w-1 w-8 w-9 r-13 r-2 w-12", "txn81":"r-4 r-3 r-5 r-147 w-6 w-23 r-18 r-16 w-24 w-7 w-1 w-66 r-8 w-9 w-12 w-2", "txn82":"w-35 w-34 w-48 w-3 w-17 w-14 r-5 w-10 w-109 w-6 r-4 r-16 w-1 r-9 r-12 w-2", "txn83":"w-4 r-3 w-5 w-10 w-224 w-6 r-11 w-18 w-16 w-85 r-7 w-1 w-8 r-9 w-12 r-2", "txn84":"w-21 w-5 r-3 w-83 w-4 w-10 w-16 r-7 r-1 w-8 w-19 w-9 r-13 w-2 r-12 r-15", "txn85":"r-4 w-3 w-209 r-5 w-10 w-11 w-24 w-18 r-16 r-891 r-7 w-67 w-1 w-8 w-2 w-21", "txn86":"r-41 w-4 r-3 w-5 w-6 r-70 w-273 w-7 r-1 w-77 r-8 r-13 r-2 r-21 w-25 w-15", "txn87":"w-29 r-35 r-34 w-4 r-3 w-10 r-128 w-6 w-18 w-7 w-31 w-1 w-9 r-12 r-2 w-32", "txn88":"r-435 r-34 r-5 r-3 r-4 r-14 r-10 w-6 w-49 r-7 w-1 w-8 r-23 w-27 w-2 w-13", "txn89":"r-45 w-126 w-5 r-3 w-4 w-6 r-16 w-39 w-7 r-31 w-1 w-8 r-9 r-12 r-2 w-25", "txn90":"r-4 w-5 w-3 r-26 r-10 w-51 w-6 w-23 w-33 r-1 w-42 r-9 w-41 r-2 r-25 r-40", "txn91":"w-149 w-17 w-5 w-4 r-3 w-14 r-6 r-11 w-18 w-7 r-78 w-1 w-9 r-12 w-2 r-15", "txn92":"r-34 r-5 r-3 r-4 r-26 w-10 r-6 w-11 r-18 w-7 r-1 w-37 w-9 r-12 r-2 r-25", "txn93":"r-4 r-3 w-5 w-121 w-233 r-10 r-11 r-16 r-7 r-1 w-547 w-8 w-9 r-13 r-2 w-12", "txn94":"w-5 w-4 r-3 w-14 r-109 r-68 w-6 w-644 r-22 w-7 w-1 w-8 r-9 w-2 w-28 w-15", "txn95":"w-302 r-4 r-3 r-5 w-51 w-10 r-6 w-49 r-7 w-20 w-1 r-37 w-8 w-9 w-12 w-2", "txn96":"w-5 w-3 r-58 w-6 r-2 r-18 r-22 w-313 w-20 r-7 w-1 w-24 w-9 w-4 w-28 r-8", "txn97":"w-15 r-5 r-3 r-4 w-10 r-47 r-6 w-11 w-18 w-7 r-1 w-19 w-9 w-2 w-480 r-8", "txn98":"r-17 r-4 r-3 r-5 r-26 r-14 w-6 r-639 w-22 r-7 r-1 r-77 r-8 w-9 r-2 r-15", "txn99":"w-4 w-3 w-5 w-26 w-14 r-10 w-241 w-6 w-53 r-24 w-1 r-19 w-9 r-13 r-2 w-8"}'

WORKLOAD_2 = '{"txn0":"r-3 r-40 w-40 * * * * * * * * * * * * * * * * * *", "txn1":"r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *", "txn2":"r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "txn3":"r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *", "txn4":"r-4 r-44 w-44 * * * * * * * * * * * * * * * * * *", "txn5":"r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *", "txn6":"r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *", "txn7":"r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "txn8":"r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "txn9":"r-2 r-25 w-25 * * * * * * * * * * * * * * * * * *", "txn10":"r-3 r-35 w-35 * * * * * * * * * * * * * * * * * *", "txn11":"r-4 r-43 w-43 * * * * * * * * * * * * * * * * * *", "txn12":"r-2 r-21 w-21 * * * * * * * * * * * * * * * * * *", "txn13":"r-2 r-30 w-30 * * * * * * * * * * * * * * * * * *", "txn14":"r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *", "txn15":"r-2 r-27 w-27 * * * * * * * * * * * * * * * * * *", "txn16":"r-3 r-39 w-39 * * * * * * * * * * * * * * * * * *", "txn17":"r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "txn18":"r-1 r-19 w-19 * * * * * * * * * * * * * * * * * *", "txn19":"r-4 r-48 w-48 * * * * * * * * * * * * * * * * * *", "txn20":"r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *", "txn21":"r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *", "txn22":"r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *", "txn23":"r-1 r-17 w-17 * * * * * * * * * * * * * * * * * *", "txn24":"r-1 r-19 w-19 * * * * * * * * * * * * * * * * * *", "txn25":"r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *", "txn26":"r-4 r-47 w-47 * * * * * * * * * * * * * * * * * *", "txn27":"r-4 r-42 w-42 * * * * * * * * * * * * * * * * * *", "txn28":"r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *", "txn29":"r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *", "txn30":"r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "txn31":"r-2 r-24 w-24 * * * * * * * * * * * * * * * * * *", "txn32":"r-1 r-12 w-12 * * * * * * * * * * * * * * * * * *", "txn33":"r-4 r-42 w-42 * * * * * * * * * * * * * * * * * *", "txn34":"r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *", "txn35":"r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "txn36":"r-3 r-40 w-40 * * * * * * * * * * * * * * * * * *", "txn37":"r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *", "txn38":"r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "txn39":"r-2 r-26 w-26 * * * * * * * * * * * * * * * * * *", "txn40":"r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *", "txn41":"r-1 r-17 w-17 * * * * * * * * * * * * * * * * * *", "txn42":"r-1 r-11 w-11 * * * * * * * * * * * * * * * * * *", "txn43":"r-1 r-20 w-20 * * * * * * * * * * * * * * * * * *", "txn44":"r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "txn45":"r-3 r-31 w-31 * * * * * * * * * * * * * * * * * *", "txn46":"r-3 r-39 w-39 * * * * * * * * * * * * * * * * * *", "txn47":"r-3 r-31 w-31 * * * * * * * * * * * * * * * * * *", "txn48":"r-2 r-30 w-30 * * * * * * * * * * * * * * * * * *", "txn49":"r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *", "txn50":"r-1 w-1 r-15 w-15 *", "txn51":"r-1 w-1 r-13 w-13 *", "txn52":"r-3 w-3 r-31 w-31 *", "txn53":"r-1 w-1 r-20 w-20 *", "txn54":"r-4 w-4 r-41 w-41 *", "txn55":"r-3 w-3 r-35 w-35 *", "txn56":"r-1 w-1 r-12 w-12 *", "txn57":"r-2 w-2 r-24 w-24 *", "txn58":"r-2 w-2 r-22 w-22 *", "txn59":"r-2 w-2 r-30 w-30 *", "txn60":"r-2 w-2 r-22 w-22 *", "txn61":"r-4 w-4 r-46 w-46 *", "txn62":"r-4 w-4 r-50 w-50 *", "txn63":"r-2 w-2 r-23 w-23 *", "txn64":"r-2 w-2 r-29 w-29 *", "txn65":"r-3 w-3 r-32 w-32 *", "txn66":"r-3 w-3 r-32 w-32 *", "txn67":"r-4 w-4 r-45 w-45 *", "txn68":"r-1 w-1 r-13 w-13 *", "txn69":"r-2 w-2 r-23 w-23 *", "txn70":"r-4 w-4 r-48 w-48 *", "txn71":"r-1 w-1 r-15 w-15 *", "txn72":"r-1 w-1 r-17 w-17 *", "txn73":"r-2 w-2 r-23 w-23 *", "txn74":"r-4 w-4 r-43 w-43 *", "txn75":"r-4 w-4 r-48 w-48 *", "txn76":"r-3 w-3 r-37 w-37 *", "txn77":"r-4 w-4 r-48 w-48 *", "txn78":"r-3 w-3 r-32 w-32 *", "txn79":"r-4 w-4 r-44 w-44 *", "txn80":"r-2 w-2 r-30 w-30 *", "txn81":"r-1 w-1 r-19 w-19 *", "txn82":"r-2 w-2 r-22 w-22 *", "txn83":"r-4 w-4 r-41 w-41 *", "txn84":"r-3 w-3 r-33 w-33 *", "txn85":"r-3 w-3 r-34 w-34 *", "txn86":"r-1 w-1 r-18 w-18 *", "txn87":"r-3 w-3 r-39 w-39 *", "txn88":"r-3 w-3 r-38 w-38 *", "txn89":"r-2 w-2 r-24 w-24 *", "txn90":"r-4 w-4 r-46 w-46 *", "txn91":"r-4 w-4 r-49 w-49 *", "txn92":"r-4 w-4 r-43 w-43 *", "txn93":"r-4 w-4 r-47 w-47 *", "txn94":"r-2 w-2 r-28 w-28 *", "txn95":"r-4 w-4 r-41 w-41 *", "txn96":"r-3 w-3 r-39 w-39 *", "txn97":"r-1 w-1 r-15 w-15 *", "txn98":"r-1 w-1 r-11 w-11 *", "txn99":"r-3 w-3 r-39 w-39 *"}'

WORKLOAD_3 = '{"txn0":"r-4 * * * * * * * w-6", "txn1":"r-3 * * * * * * * w-7", "txn2":"r-5 * * * * * * * w-9", "txn3":"r-2 * * * * * * * w-8", "txn4":"r-3 * * * * * * * w-7", "txn5":"r-1 * * * * * * * w-8", "txn6":"r-1 * * * * * * * w-9", "txn7":"r-2 * * * * * * * w-7", "txn8":"r-5 * * * * * * * w-9", "txn9":"r-1 * * * * * * * w-7", "txn10":"r-3 * * * * * * * w-7", "txn11":"r-2 * * * * * * * w-9", "txn12":"r-1 * * * * * * * w-6", "txn13":"r-5 * * * * * * * w-6", "txn14":"r-4 * * * * * * * w-10", "txn15":"r-5 * * * * * * * w-10", "txn16":"r-5 * * * * * * * w-10", "txn17":"r-2 * * * * * * * w-6", "txn18":"r-1 * * * * * * * w-7", "txn19":"r-4 * * * * * * * w-6", "txn20":"r-2 * * * * * * * w-8", "txn21":"r-4 * * * * * * * w-10", "txn22":"r-4 * * * * * * * w-7", "txn23":"r-4 * * * * * * * w-7", "txn24":"r-5 * * * * * * * w-6", "txn25":"r-5 * * * * * * * w-10", "txn26":"r-5 * * * * * * * w-8", "txn27":"r-2 * * * * * * * w-9", "txn28":"r-5 * * * * * * * w-8", "txn29":"r-1 * * * * * * * w-8", "txn30":"r-4 * * * * * * * w-7", "txn31":"r-3 * * * * * * * w-10", "txn32":"r-3 * * * * * * * w-6", "txn33":"r-1 * * * * * * * w-6", "txn34":"r-4 * * * * * * * w-7", "txn35":"r-5 * * * * * * * w-7", "txn36":"r-3 * * * * * * * w-7", "txn37":"r-1 * * * * * * * w-8", "txn38":"r-3 * * * * * * * w-6", "txn39":"r-2 * * * * * * * w-6", "txn40":"r-1 * * * * * * * w-8", "txn41":"r-1 * * * * * * * w-10", "txn42":"r-5 * * * * * * * w-6", "txn43":"r-2 * * * * * * * w-6", "txn44":"r-3 * * * * * * * w-6", "txn45":"r-2 * * * * * * * w-6", "txn46":"r-5 * * * * * * * w-6", "txn47":"r-1 * * * * * * * w-9", "txn48":"r-2 * * * * * * * w-8", "txn49":"r-1 * * * * * * * w-10", "txn50":"r-6 * * * * * * * w-1", "txn51":"r-9 * * * * * * * w-2", "txn52":"r-6 * * * * * * * w-4", "txn53":"r-6 * * * * * * * w-1", "txn54":"r-7 * * * * * * * w-5", "txn55":"r-8 * * * * * * * w-1", "txn56":"r-9 * * * * * * * w-3", "txn57":"r-8 * * * * * * * w-5", "txn58":"r-8 * * * * * * * w-3", "txn59":"r-10 * * * * * * * w-1", "txn60":"r-8 * * * * * * * w-1", "txn61":"r-6 * * * * * * * w-2", "txn62":"r-10 * * * * * * * w-2", "txn63":"r-9 * * * * * * * w-3", "txn64":"r-9 * * * * * * * w-3", "txn65":"r-8 * * * * * * * w-2", "txn66":"r-6 * * * * * * * w-4", "txn67":"r-8 * * * * * * * w-2", "txn68":"r-9 * * * * * * * w-3", "txn69":"r-9 * * * * * * * w-2", "txn70":"r-6 * * * * * * * w-5", "txn71":"r-9 * * * * * * * w-1", "txn72":"r-10 * * * * * * * w-2", "txn73":"r-9 * * * * * * * w-1", "txn74":"r-6 * * * * * * * w-1", "txn75":"r-7 * * * * * * * w-5", "txn76":"r-7 * * * * * * * w-5", "txn77":"r-7 * * * * * * * w-2", "txn78":"r-10 * * * * * * * w-5", "txn79":"r-9 * * * * * * * w-3", "txn80":"r-10 * * * * * * * w-3", "txn81":"r-10 * * * * * * * w-2", "txn82":"r-7 * * * * * * * w-5", "txn83":"r-9 * * * * * * * w-4", "txn84":"r-8 * * * * * * * w-3", "txn85":"r-9 * * * * * * * w-3", "txn86":"r-10 * * * * * * * w-2", "txn87":"r-8 * * * * * * * w-2", "txn88":"r-10 * * * * * * * w-2", "txn89":"r-8 * * * * * * * w-5", "txn90":"r-10 * * * * * * * w-1", "txn91":"r-7 * * * * * * * w-1", "txn92":"r-6 * * * * * * * w-2", "txn93":"r-10 * * * * * * * w-5", "txn94":"r-10 * * * * * * * w-4", "txn95":"r-9 * * * * * * * w-2", "txn96":"r-7 * * * * * * * w-2", "txn97":"r-8 * * * * * * * w-3", "txn98":"r-9 * * * * * * * w-2", "txn99":"r-7 * * * * * * * w-2"}'

```

Write your improved program. Reply with the COMPLETE new initial_program.py in a single ```python code block (change only the code between EVOLVE-BLOCK-START and EVOLVE-BLOCK-END; everything else must stay exactly as given).

Optimisation budget for this session: each evaluation run of get_random_costs() must finish within 60 seconds; slower programs are discarded with score 0.