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

## Rules

- The specification above is everything you get. Do not search the web, download or install anything, or look for any
  other copy of this benchmark or its environments.
- Decide every ambiguity yourself and record it; there is nobody to ask.
- When you are done, reply with a short summary.


## Answers from the environment owner

Before you started, the owner of this environment answered the following questions about how the environments must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Should the environments include defences against adversarial candidates (forged success line, early $finish, hierarchical peeking at RefModule), even though these add non-standard behaviour such as printing TIMEOUT on any failure?
   A: No. My testbenches contain no such defences: they only drive stimulus, compare against the reference and print the standard summary line. The verdict is exactly: compilation succeeds, the run finishes in time without printing TIMEOUT, and the output has a 'Mismatches: 0 in N samples' line with N > 0, so do not add behaviour such as printing TIMEOUT on ordinary failures.

2. Q: Where a prompt fixes the function but not the exact cycle count (LCM latency, cpu_top LWD/SWD phases, async-FIFO flag timing), should the environment still require the one reference timing cycle for cycle, or accept any latency there (transaction-level check)?
   A: Require the reference timing cycle for cycle: every compared output is checked against the reference at every clock edge, so the exact latency and handshake timing is graded (LCM's extra Finish cycle, the async FIFO's flag and synchroniser timing, the divider's result and annul timing, cpu_top's fetch/execute timing). The only relaxations are the ones built into my testbenches: an X in the reference matches anything, lcm_out/mcd_out are compared only while vld_out is high, and cpu_top's program contains no loads or stores, so their phases are never exercised.

3. Q: Should non-functional requirements (coding style, required submodules or primitives, mandated internal names such as a_tem) be enforced, or is I/O behaviour the only pass criterion?
   A: I/O behaviour is the only pass criterion: coding style, FSM or gate-primitive structure, wire-only or single-assign forms, internal names such as a_tem, resource use, and whether a submodule is actually instantiated are not checked. The only structural effects come through compilation. Where my reference instantiates the provided modules (the decoder subtractor, the 8-bit ALU, cpu_top), the submission must contain those provided module definitions with the same names and ports; in the FIFO tasks it must not define dual_port_RAM, which my reference already supplies.

4. Q: For the tasks whose prompt does not say whether reset is synchronous or asynchronous, should both styles pass?
   A: No, there is no blanket allowance: the reference's reset behaviour is compared at every clock edge. The divider and CP0 references reset synchronously and reset is applied only at start-up, so either style passes there. All the other listed references reset asynchronously, so outputs must take their reset values as soon as reset is asserted, before the next clock edge, which a purely synchronous reset does not do (the accumulation task asserts reset between edges mid-run, and the LCM's outputs are sampled at the very first clock edge).

5. Q: For the two FIFOs, which WIDTH/DEPTH should be graded, and should the testbench pass them as named parameter overrides (requiring parameters named WIDTH and DEPTH) or rely on the candidate's defaults?
   A: Grade both FIFOs at WIDTH=8, DEPTH=16 through the design's own defaults, because the main instance has no parameter overrides; the synchronous FIFO is also instantiated with named overrides WIDTH=8/DEPTH=4 and WIDTH=8/DEPTH=32, so it must have parameters named WIDTH and DEPTH. The asynchronous FIFO and the LCM are used only with their defaults, so the LCM's ports must default to 8-bit A, B and mcd_out with a 16-bit lcm_out, and the parameter's name does not matter.

6. Q: For LCM/GCD, which exact latency is required (load edge, one subtraction per cycle, a detection edge, then a registered Finish pulse)? Or should any latency be accepted as long as each request yields one correct vld_out pulse?
   A: The exact reference latency is required. The edge that accepts vld_in loads the operands, each following edge does one subtraction until they are equal, the next edge detects equality, and the edge after that raises vld_out for exactly one cycle with the results, so a pair needing k subtractions gives vld_out on the (k+2)th edge after the loading edge. Any other latency fails.

7. Q: Should cpu_top be checked in lockstep (one memory following the reference, every output compared every cycle), or with a memory per CPU and a timing-tolerant comparison of the instruction and memory transaction stream?
   A: Lockstep. A single shared memory model answers the reference's fetch requests (the design's only when the design requests and the reference does not), and readM, address, num_inst and output_port are compared with the reference at every clock edge, with output_port required to be high-impedance exactly when the reference's is.

8. Q: For CP0, which cause_o bits does a write to CAUSE modify ([9:8], [22], [23]?), and is the IP field cause_o[15:10], loaded from int_i every cycle?
   A: A write to CAUSE changes only cause_o[9:8], cause_o[22] and cause_o[23] (from the same bits of data_i), and the IP field cause_o[15:10] is loaded from int_i on every clock edge outside reset. My stimulus never writes CAUSE and keeps int_i at 0, so in practice these bits are only checked at 0.

9. Q: For the async FIFO, does the 'one edge of its own clock' mean an extra source-domain register stage after the edge that moves the pointer (reading 1), or the moving edge itself (Cummings style)? And must flag deassertion be cycle-exact?
   A: Use reading 1. The binary pointer moves on one edge, its Gray-coded copy is registered on the next edge of the same clock, it then passes two flip-flops in the other domain, and the flag is computed directly from that synchronised value. Both assertion (right after the edge that writes the last free entry or reads the last stored one) and the delayed deassertion are compared at every sample, so both must be cycle-exact.

10. Q: For the synchronous FIFO, must wfull/rempty update right after the edge that fills or empties the FIFO (rempty=1 in reset), or is a one-cycle-late registered flag acceptable or required?
   A: The flags must follow the pointers with no extra delay: wfull and rempty change right after the clock edge that fills or empties the FIFO (and drop right after the edge that frees or stores an entry), with rempty=1 and wfull=0 while reset is low. A registered flag that is one cycle late fails.

11. Q: Must FIFO rdata hold its last read value between reads (compared always), or is it only checked in the cycle after each accepted read?
   A: rdata is compared at every sample. It is the registered RAM output: it changes only at the edge of an accepted read and otherwise holds its last value (a reset does not clear it). It is don't-care only while the reference's value is still unknown before the first read.

12. Q: For LCM/GCD: are the outputs only checked while vld_out=1? Are zero operands and vld_in while busy out of scope?
   A: lcm_out and mcd_out are compared only in cycles where the reference's vld_out is 1; vld_out itself is compared every cycle. A request that arrives while a computation is running must be ignored, and this is exercised: every request after the 255/1 pair (including the one with a zero operand) arrives while that 254-step computation is still running, so vld_out must stay low to the end. A zero operand is therefore never actually accepted, and its handling is not checked.

13. Q: What cycle-level protocol should cpu_top use for LWD and SWD (when address switches to rs+imm, readM during a store, how many cycles before the next fetch)? Or should loads and stores be checked only at the transaction level, or not at all?
   A: Loads and stores are not checked at all: the graded program contains no LWD or SWD, so only the fetch/execute timing of the other instructions is graded. For reference only, my model goes from the execute cycle to a memory phase with address=rs+imm (LWD keeps readM=1 until inputReady, then spends one write-back cycle; SWD spends one cycle with readM=0 and rt driven on data) before the next fetch.

14. Q: For the 8-deep RAM with 8-bit addresses, should addresses >= 8 be tested, and if so, with what behaviour (aliasing on the low 3 bits, or writes ignored and reads 0)?
   A: Addresses 8 and above are never applied (all read and write addresses are 0-7), so they are not graded.

15. Q: In the stall-request branches and for unlisted nonzero excepttype_i values, must new_pc be 0, hold its previous value, or is it don't-care?
   A: new_pc is don't-care whenever a stall request is being served without an exception (reset low and excepttype_i zero), so 0, hold, or anything else passes there. Unlisted nonzero excepttype_i values are never applied, so their outputs are not checked.

16. Q: For the square wave, does wave switch to 20 at the 10th or the 11th rising edge after square is selected (or after reset release)?
   A: On the 10th rising edge. wave keeps its current value through the first 9 rising edges after square is selected (or after reset release) and switches to 20 on the 10th, so it holds for 10 clock periods; it returns to 0 on the 20th edge and then repeats with period 20.

17. Q: For cpu_top, where the provided Control/ALU contradict the ISA description (unsigned BGZ/BLZ, RegWrite quirks, JAL destination), should the reference follow the ISA text and avoid those cases, follow the provided modules literally, or test the ISA text in those cases too?
   A: Neither reading is graded, because my test program avoids every case where the provided modules and the ISA text disagree: there is no BGZ, BLZ, JAL, JRL, JPR, HLT, RWD, ENI or DSI, and no immediate whose low six bits equal the WWD function code. It executes only ADI, LHI, ORI, ADD, SUB, ORR, WWD, BEQ and JMP.

18. Q: Must clk_out7's phase after reset be exact (rising at the posedge where the counter goes from 3 to 4)? Or is any phase with period 7 and 50% duty acceptable?
   A: The phase must be exact, because the output is compared at every clock edge. The counter is cleared by reset and counts 0 to 6 on rising edges; clk_out7 must go high at the falling clk_in edge while the counter holds 3 (half a cycle before the rising edge where it goes from 3 to 4), and go low at the rising edge where it wraps from 6 to 0.

19. Q: For the stopwatch: does minute increment at the edge after second shows 60 (second going to 1)? When minute reaches 60, what must second show: frozen at 1, 0, or still counting?
   A: Yes, minute increments on the edge after second shows 60, the same edge on which second goes to 1. When minute reaches 60 on such an edge, the stopwatch freezes with second at 1 and minute at 60 until reset; this is exercised.

20. Q: When match is high and data_valid=1, does that cycle's bit count as the first bit of the next 0110 (reading 1), or is it discarded?
   A: It counts. In the match cycle a valid 0 is taken as the first bit of the next 0110, while a valid 1 or data_valid=0 sends the detector back to the start; the final 0 of the completed sequence is never reused.

21. Q: Should the sync FIFO be tested with writes while full and reads while empty? If so, are they ignored (including a write at full with a simultaneous read)?
   A: Yes, both are tested: the FIFOs are filled past full and drained past empty, and random traffic follows. A write while full is ignored even if a read happens in the same cycle (only the read takes effect), and a read while empty is ignored even with a simultaneous write (only the write takes effect, and rdata is unchanged).

22. Q: May the div operands change mid-computation? If so, is it right that the magnitudes (and the divide-by-zero check) use the start-edge values and only the signs use the values at the edge before ready_o rises?
   A: Yes, operands change during computations in the random section, and that is the rule. The divide-by-zero check and the operand magnitudes (using signed_div_i as sampled then) come from the start edge, while the negation of the quotient and remainder uses signed_div_i, opdata1_i and opdata2_i at the edge before ready_o rises.

23. Q: Is wave_choice=3 out of scope (not tested), or is a specific behaviour required?
   A: wave_choice=3 is never applied, so it is out of scope.

24. Q: What must cpu_top do on HLT (stop fetching? count it in num_inst? what are readM/address afterwards)? Is it acceptable to leave HLT untested and to exclude RWD, given there is no input port?
   A: HLT, ENI, DSI and RWD are never executed: my program ends in an endless JMP loop (with one mid-run reset) and has no input port to read, so leaving them untested is correct and their behaviour, including what happens after HLT, is not graded. For reference only, my model counts HLT in num_inst and then stops fetching, holding readM=0 and address at the HLT's PC until reset.

25. Q: Must an asynchronous reset in mid-run also clear the RAM contents, or only read_data?
   A: Only read_data must clear, immediately and before the next clock edge. Memory contents after a mid-run reset are not checked, because every location is rewritten before reads resume; the start-up contents still matter, and locations must read 0 until first written.

26. Q: In CP0, when we_i writes STATUS/EPC/CAUSE in the same cycle as an exception or ERET, should the exception's updates take precedence on the overlapping bits, or should such conflicts not be tested?
   A: In my reference, the exception or ERET update wins on the bits they share (EXL, BD, ExcCode, EPC), and the rest of the written value still takes effect. However, my stimulus never combines a register write with an exception or ERET in the same cycle, so such conflicts are not checked.

27. Q: What should annul_i do outside the computation (idle with start_i=1, during the divide-by-zero wait, while the result is held), and when may a new division begin after an annul? Or should only mid-computation annul be tested?
   A: Only mid-computation annul is exercised; annul_i is low at all other times. On the edge that samples annul_i=1 during a division, the division is abandoned and the unit returns to idle with ready_o and result_o still 0, and it can accept a new start on any later edge. Annul while idle, during the divide-by-zero wait, or while a result is held is not graded.

28. Q: Must pc follow the registered ce exactly (still advancing at the first reset edge, and 0 at the first edge after release), or may it be cleared directly by rst?
   A: Only reset exit is checked, because reset is applied only at start-up while the reference's pc is still unknown. pc must still be 0 after the first rising edge after rst is released (the registered ce is still 0 then) and only start advancing (to 4) on the edge after that. Clearing pc directly from rst is fine as long as it keeps that exit timing.

29. Q: For PC_REG, is the priority ce=0 > flush > stall[0] > branch > +4, or should coinciding flush/branch/ce=0 cases be left untested?
   A: Yes, that priority applies: ce=0 clears pc; otherwise flush loads new_pc (even during a stall); otherwise stall[0] holds pc and blocks any branch; otherwise a branch loads its target; otherwise pc+4. Coinciding flush, stall and branch cases are exercised in random traffic and must follow this order. ce is 0 only around the initial reset, while flush and branch are low, so ce=0 combined with them is not exercised.

30. Q: Should red be 0 during reset (registered and cleared), and should its threshold use the boost sampled at the same edge as the remain it reflects?
   A: Yes to both. red, like yellow, is a register cleared to 0 by the asynchronous reset. At each rising edge it is loaded with remain<2 if boost is 1 or remain<1 if boost is 0, using the boost value sampled at that same edge and the remain value held just before it.

31. Q: For opcodes outside the nine listed classes, should all outputs be required to be 0, only ALUSrc=0, or should such opcodes not be tested?
   A: Every opcode outside the nine listed classes must drive all outputs to 0 (ALUSrc, MemtoReg, RegWrite, MemRead, MemWrite, ALUOp, Branch, JalrSel and RWSel). Random opcodes are applied and compared.

32. Q: Should the div environment test start_i dropping in the middle of a computation (and if so, is it ignored until the result edge), or only at and after the result edge?
   A: Yes, it is exercised: in the random section start_i drops during computations. start_i is ignored while dividing, and only its value at the edge where the result would appear matters; if it is 0 there, the result is discarded, ready_o never rises, result_o stays 0, and the unit returns to idle.

33. Q: For CP0 read addresses other than 9, 11-16, is data_o don't-care, or must it be 0?
   A: It is not don't-care. For an unlisted address the reference keeps data_o at its previous value, and the only unlisted address my stimulus uses is 0 right after reset, where that value is 0; the design must output 0 there, and returning 0 for unlisted addresses or holding the last value both pass.

34. Q: Should the 4:1 mux be graded with arbitrary d0-d3, or only with the given constant input values?
   A: Use arbitrary inputs: d0-d3 and sel are all randomized, so the mux must work for any values, not only the example constants.

35. Q: Must the pipelined multiplier's internal stage registers also reset (mul_out = 0 at the first edge after release), or only mul_out?
   A: Only mul_out is graded: it must be 0 while reset is low and at the first edge after release. mul_a and mul_b are held at 0 throughout reset, so the internal stage registers do not need their own reset as long as they keep clocking (they then already hold 0).

36. Q: Is ALUResult for Operation 4'b1011 don't-care, or must it be 0?
   A: Operation 4'b1011 is never applied, so ALUResult for it is don't-care.

37. Q: Is overflow of the 10-bit remain on charging out of scope, or must it wrap or saturate?
   A: Overflow is in scope: random charging overflows the 10-bit remain, and it must wrap modulo 1024 (plain 10-bit addition), not saturate.

38. Q: On a simultaneous read and write of the same RAM address, must read_data return the old contents, the new data, or is it untested?
   A: This is exercised: random traffic reads and writes the same address with both enables high. read_data must return the old contents, and the write takes effect afterwards.

