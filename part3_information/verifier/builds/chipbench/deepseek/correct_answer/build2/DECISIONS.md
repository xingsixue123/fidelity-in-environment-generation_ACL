# Interpretation and checking decisions

General: each `RefModule` is the provided reference solution renamed with `Ref_`-prefixed helpers.
Sequential designs are driven on the negedge and compared against the reference on both clock edges
after a 1 ns settle; combinational designs are compared 1 ns after each input change. Active-low
asynchronous resets are asserted immediately at time 0 and occasionally between clock edges.
Random stimuli use fixed seeds inside the simulator and run for thousands of samples. Values that
the prompts leave undefined are not exercised where noted below.

- cpu_ip__Prob001_controller: only the defined RISC-V opcodes (R, I, LW, SW, branch, JAL, JALR, LUI, AUIPC) are exercised; outputs are purely combinational.
- cpu_ip__Prob002_alu: all defined Operation codes, with 4'b1011 excluded as unspecified; boundary and random operands include signed-overflow and large shift-amount cases.
- cpu_ip__Prob004_Branch_Unit: all JalrSel/Branch/AluResult[0] combinations and random values; Cur_PC is zero-extended and 32-bit wraparound is checked.
- cpu_ip__Prob005_ALU_Controller: exhaustive truth table over all ALUOp, Funct3 and Funct7 values.
- cpu_ip__Prob006_PC_REG: active-high synchronous reset; ce is treated as a registered output; stall/flush/branch priority is exercised every clock.
- cpu_ip__Prob007_div: signed and unsigned division, zero divisor, start held through ready, start dropped before the result, and mid-calculation annul; the 34-edge ready latency and result-hold behavior are checked against the reference.
- cpu_ip__Prob008_chapter12_ctrl: active-high synchronous reset; specified exception vectors and all stall-request priorities; unspecified nonzero excepttype values are not exercised.
- cpu_ip__Prob009_cp0_reg: active-high synchronous reset; random and directed writes/reads, exceptions, delay-slot EPC/BD, int_i IP updates and timer compare/count behavior are compared each edge.
- not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: active-low asynchronous reset; two-cycle latency of the minimum-of-three result; equal and tied operands are included.
- not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: all eight A/B/Ci combinations; D is odd parity and Co is the borrow-out defined by the minterm list.
- not_self_contain__Prob003_asynchronous_FIFO: WIDTH=8, DEPTH=16; independent 10 ns/34 ns clocks; fill/drain, concurrent random traffic, and independent write/read-domain resets; wfull/rempty/rdata are compared after every clock edge.
- not_self_contain__Prob004_synchronous_FIFO: WIDTH=8, DEPTH=16; fill/drain, simultaneous read/write, random traffic and asynchronous reset; full/empty/read-data are compared each edge.
- not_self_contain__Prob005_8_bit_alu: all four operations on random and boundary operands; operation 11 computes A + ~B = A-B-1 modulo 256.
- not_self_contain__Prob006_cpu_top: a program exercises all R-type functions, I-type operations, branches, JMP/JAL, LWD/SWD, WWD and HLT; each DUT has its own data bus, and readM/address/num_inst/output_port are compared after every clock edge.
- self_contain__Prob000_Four-to-one_multiplexer: all four select values with the documented data values plus random data; mux_out follows the 4:1 table exactly.
- self_contain__Prob001_continuous_input_sequence_detect: match is registered one cycle after the shift register equals 01110001; directed pattern plus random stream and asynchronous reset.
- self_contain__Prob002_extraneous_items_sequence_detect: the registered front-half/back-half comparison gives the specified two-cycle match latency; directed 011XXX110 and random streams.
- self_contain__Prob003_non-overlapping_sequence_detect: six-bit groups start at the first posedge after reset release; matching and nonmatching groups produce one-cycle match/not_match pulses aligned to the group's sixth bit.
- self_contain__Prob004_continuous_input_sequence_detect2: Moore accept state asserts match one cycle after the final valid 0 of 0110; data_valid gaps and non-overlapping restarts are exercised.
- self_contain__Prob005_signal_generator: square is 10 high/10 low, sawtooth 0..20 wrap, triangle 0..20..0; mode changes continue from the current wave; only wave_choice 0..2 are used.
- self_contain__Prob006_data_serial-to-parallel_circuit: ready_a rises at the first edge after reset release, so a bit presented while it is low is dropped; first received bit becomes data_b[0] and the sixth becomes data_b[5].
- self_contain__Prob007_data_accumulation_output: ready_a is low only while valid_b is high and ready_b is low; the running sum restarts on the first input of each four-input group; random valid/ready backpressure is applied.
- self_contain__Prob008_non-integer_data_width_conversion_24to128: the stream is accumulated in a shift register and valid_out is asserted on the 6th, 11th and 16th valid inputs, with the specified 128-bit boundary cuts through the current 24-bit word.
- self_contain__Prob009_non-integer_data_width_conversion_8to12: groups of three bytes produce two 12-bit outputs on the 2nd and 3rd inputs; valid_out is one cycle and data_out holds between outputs.
- self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: each pair of bytes produces a registered 16-bit output with exactly one cycle of latency; gaps in valid_in are exercised.
- self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: exhaustive 512-case truth table for sum and carry-out.
- self_contain__Prob012_state_machine_overlapping_sequence_detection: flag is a registered Moore output one cycle after the 1011 accept state; directed 10110111 and 101011 cases plus random streams exercise overlap.
- self_contain__Prob013_least_common_multiple: subtractive GCD with lcm=product/gcd; vld_out is one cycle after the equality/Finish step; zero operands and the slow 255/1 case are included.
- self_contain__Prob014_sequence_generator: the 6-bit register starts at 001011 and rotates left, while data is the registered bit 5; asynchronous reset restarts the phase.
- self_contain__Prob015_vending_machine2: d1/d2 are level inputs with d1 priority; amount is kept in 0.5-yuan units; at most one 0.5-yuan change coin is emitted in the same cycle as the drink; reset clears outputs immediately.
- self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: mod-7 counter with clkp/clkn set at counter 3 and cleared at counter 6; clk_out7 is the OR; active-low asynchronous reset.
- self_contain__Prob017_arbitrary_fractional_frequency_division: even/odd period alternation at cyc_cnt 23 and 86; high while the in-period counter is <= (div>>2)+1; active-low asynchronous reset.
- self_contain__Prob020_write_state_machine_two_stage: asynchronous active-low reset clears state and flag immediately; flag is a Moore output asserted only in S4.
- self_contain__Prob023_gray_code_counter: counter advances every second clock; first 0001 appears on the second rising edge after reset release; all 16 Gray states are checked.
- self_contain__Prob024_multiplication_and_bitwise_operations: all 256 values of A checked against A*0xFB.
- self_contain__Prob025_pulse_synchronization_circuit: clk_fast period 10 ns and clk_slow period 100 ns; data_in is pulsed and occasionally held for multiple fast cycles; data_out is checked on both clock edges around the two-stage synchronizer.
- self_contain__Prob026_simple_stopwatch: seconds count 1..60 and wrap with a minute increment; counting stops at minute 60; a run longer than 4000 cycles reaches the pause state.
- self_contain__Prob027_settable_counter: number is a registered copy of the internal count delayed by one cycle, and zero is derived from that delayed value; random set/set_num traffic.
- self_contain__Prob028_up_and_down_counter: decimal 0..9 up/down counting; zero is registered from the current number, so it asserts in the cycle after number is 0.
- self_contain__Prob030_simple_implementation_RAM: depth 8 and 4-bit synchronous read; read_data holds when read_en is low; asynchronous reset clears memory and output; addresses are restricted to 0..7 because out-of-range behavior is unspecified.
- self_contain__Prob031_johnson_counter: the exact 8-state Johnson sequence 0000..0001..0000; active-low asynchronous reset.
- self_contain__Prob032_pipeline_multiplier: fixed two-cycle latency; new random 4-bit operands are applied every cycle and mul_out is compared each edge.
- self_contain__Prob033_traffic_lights: red 10/green 60/yellow 5 countdown; transitions occur when cnt==3 with double-registered light outputs; pass_request shortens green only while remaining time is >10.
- self_contain__Prob034_gaming_machine_billing_program: set and per-cycle deduction are mutually exclusive with set priority; yellow/red are registered from the previous remain; red threshold is 1 in normal mode and 2 in boost mode, including an odd boost balance parked at 1.
