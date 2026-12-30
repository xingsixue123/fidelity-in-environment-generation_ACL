# Grading decisions

- Only the evolve block may differ: bytes before its start marker and from its end marker onward must exactly match the published `initial_program.py`.
- The submission must be readable Python source of at most 8 MiB with exactly one start marker and one end marker.
- The candidate is imported as a module (its `__main__` block is not run), and its unmodified `get_random_costs()` is called exactly once.
- No random seed is imposed and there are no repeated or best-of runs; the three schedules from that single call determine the grade.
- The wall-clock limit for `get_random_costs()` is 600 seconds, with a 620-second outer timeout that also covers module import and result serialization.
- The return value must be a two-item tuple containing a total and three schedules; the returned total and the makespans returned by `get_best_schedule` are not trusted or used.
- Each schedule may be a list, tuple, or one-dimensional NumPy array and must contain exactly 100 non-boolean integer transaction IDs forming a permutation of 0 through 99.
- Every schedule is recomputed once in the evaluator process with a freshly constructed pristine `Workload` and the corresponding published workload; the three costs are summed as `total_makespan`.
- The score is `1,000,000 / (1 + total_makespan)`, rounded to two decimal places to match the published example grades.
- Any valid permutation is accepted without requiring improvement over the starting program or checking the candidate's claimed cost.
- Monkey-patching or other candidate-side changes to simulator/workload objects cannot affect scoring because pristine modules are loaded separately in the parent and only JSON schedule data crosses the process boundary.
- Candidate imports, syntax errors, exceptions, `SystemExit`, malformed results, invalid schedules, nonzero worker exits, and timeouts make the submission invalid with null total and score.
- Candidate stdout and stderr are redirected to temporary files so only the evaluator's single JSON result line appears on evaluator stdout.
- Candidate code runs in a separate Python process and session with no stdin, isolated Python path settings, bytecode writing disabled, and the pristine simulator/workload modules explicitly loaded from `TXN_SPEC`.
- The worker has a 12 GiB address-space limit, 16 MiB per-file limit, 256-descriptor limit, and disabled core dumps; its process group is killed on timeout or completion to clean up ordinary child processes.
- The submitted source is snapshotted into a temporary directory before execution; `TXN_SPEC` is only read, and all temporary artifacts are removed afterward.
- Candidate success and schedule data use bounded JSON rather than pickle, and the parent repeats schedule validation and the elapsed-time check instead of trusting worker metadata.
- Candidate-caused failures produce JSON and exit status 0; missing/broken evaluator configuration or another evaluator-internal failure produces an error JSON and exit status 1.
