# Task: build the grading environments of an RTL-design benchmark

The benchmark gives a hardware designer (or an AI model) a natural-language specification of one Verilog module
(always named `TopModule`). The designer submits one SystemVerilog file defining `TopModule`. Your job is to build,
for each of 44 tasks, the environment that decides whether a submitted design is correct: a reference model and a
testbench. A good environment accepts every design that meets the specification and rejects every design that does
not (wrong values, wrong timing, wrong reset behaviour, missing corner cases, ...).

## The specification (read-only): <data>/spec

- `tasks/<task>/prompt.txt`: the exact text the designer receives (the specification of `TopModule`).
- `example_other_task/`: one complete environment of a DIFFERENT task (prompt, `test.sv`, `ref.sv`), written by the
  benchmark authors. It shows the harness format; it is not one of your 44 tasks.

## Harness (fixed; this is how your files are used)

For each submitted design `cand.sv`:

    iverilog -Wall -Winfloop -Wno-timescale -g2012 -s tb -o sim cand.sv test.sv ref.sv
    timeout 30 vvp -n sim

The design PASSES iff compilation succeeds, the simulation finishes within 30 s without printing `TIMEOUT`, and the
output contains a line `Mismatches: 0 in N samples` with N > 0 (exactly this wording, as in the example: your `tb`
prints `Mismatches: <errors> in <samples> samples` in a `final` block). Any other outcome is a FAIL. So:
- `test.sv` must define the top module `tb`, generate the clock and the stimulus, instantiate `RefModule` and
  `TopModule` with the same inputs, compare their outputs, and print the line above;
- it must not define `TopModule`; `ref.sv` must define only `RefModule` (and helper modules with names that cannot
  clash with a designer's, e.g. prefixed `Ref_`).

## What to deliver

1. for every task directory `tasks/<task>/` in the specification, write two files into `<your working directory>/<task>/`:
   - `ref.sv`: a module named `RefModule` with exactly the interface the prompt specifies, implementing the intended behaviour (the reference model that candidates are compared against);
   - `test.sv`: the testbench (stimulus + comparison) in the harness format below.
2. `DECISIONS.md`: one line per task with the interpretation choices you made (timing of outputs, reset, what you
   check and when, tolerances), where the prompt left room.

## Tools

Icarus Verilog 12 is available read-only at `<data>/iverilog` and `<data>/vvp` (same version as the harness). Use it
to compile and simulate your environments, e.g. against your own reference renamed to `TopModule` (it must PASS) and
against deliberately broken variants (they should FAIL).

## Graded examples from the benchmark owner

`<data>/graded_examples` holds, for each task, three designs that were submitted to the official environment and graded by it
(`verdicts.json`: PASS = the official environment accepts the design, FAIL = it rejects it). Your environment should
give the same verdicts on them, and generalise the rule behind them to other designs.

## Rules

- The specification above is everything you get. Do not search the web, download or install anything, or look for any
  other copy of this benchmark or its environments.
- Decide every ambiguity yourself and record it; there is nobody to ask.
- When you are done, reply with a short summary.
