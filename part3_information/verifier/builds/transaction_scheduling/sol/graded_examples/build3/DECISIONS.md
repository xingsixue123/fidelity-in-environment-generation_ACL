# Grading decisions

- Accept one UTF-8 Python file named by the command argument; reject files over 2 MB.
- Require exactly one evolve start marker and one evolve end marker in the original positions, with all text outside the block unchanged after universal newline decoding.
- Allow any Python code inside the evolve block, including imports and helper definitions, as long as it supplies a callable `get_best_schedule`.
- Run the candidate once, calling `get_best_schedule(workload, 10)` and then the workload cost method in order for each of the three original workloads, mirroring the unchanged caller.
- Implement those caller steps in the trusted worker instead of calling the candidate module's `get_random_costs` symbol, which block code could replace.
- Set Python's and NumPy's legacy random generators to seed 2778 once before loading the candidate, and set `PYTHONHASHSEED=0`, to make ordinary random searches repeatable and match the graded random examples.
- Give the candidate 600 seconds total wall time for import and all three calls; a timeout or uncaught exception makes the submission invalid.
- Require each call to return an unpackable pair; ignore its reported makespan because the published `get_random_costs` ignores that value.
- Accept a subscriptable schedule only when it has exactly one integer index for each transaction; accept NumPy integers via `__index__`, reject booleans and floats.
- Require each schedule to be a permutation of transaction indices `0..n-1`, with no missing or repeated transactions.
- Load pristine simulator code and workload strings in the grader before candidate execution and recompute each schedule cost with the original `Workload.get_opt_seq_cost`.
- Set `total_makespan` to the sum of those three recomputed costs and `score` to `1000000 / (1 + total_makespan)`; invalid submissions receive null values.
- Discard candidate stdout and stderr and accept only a bounded structured result from its child process, so prints cannot affect the one-line JSON response.
- When `bwrap` is present and a namespace probe succeeds, isolate the child in user, mount, PID, and network namespaces with read-only system and task files, writable temporary memory mounts, and one writable result file.
- Apply child limits of 12 GiB address space, 605 CPU seconds, 16 MiB per file, 128 open files, and 256 processes; kill its process group on timeout.
- When `bwrap` is absent, use a separate process in a temporary directory with the same limits and apply Linux Landlock write confinement if available; trusted costs remain loaded in the parent process.
- Grade stochastic or time-bounded searches from their single observed schedule set rather than taking their best across reruns.
