cpu_ip__Prob001_controller: Combinational decode; all 128 opcodes checked, with defaults zero for unsupported opcodes.
cpu_ip__Prob002_alu: Purely combinational; undefined operation 1011 returns zero; directed signed/shift corners plus randomized checks.
cpu_ip__Prob004_Branch_Unit: Purely combinational, 32-bit modular arithmetic; JALR has BrPC priority over an ordinary taken branch.
cpu_ip__Prob005_ALU_Controller: Exhaustive combinational decode of every ALUOp/Funct7/Funct3 input combination.
cpu_ip__Prob006_PC_REG: Positive-edge synchronous reset and ce; flush overrides stall, otherwise stall suppresses branch/increment, and ce low clears pc.
cpu_ip__Prob007_div: Synchronous active-high reset; checks 34-edge normal and 2-edge divide-by-zero latency, result holding, early start removal, cancellation, and final sign sampling.
cpu_ip__Prob008_chapter12_ctrl: Combinational outputs; reset and exceptions override stalls, memory/ex/id/if stall priority follows the prompt, unknown nonzero exceptions flush with new_pc zero.
cpu_ip__Prob009_cp0_reg: Positive-edge synchronous state reset with combinational reads; checks write/exception priority, delay slots, writable Cause bits, interrupts, timer, and read map.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Asynchronous active-low reset; unsigned minimum has exactly the stated two-edge input-to-output latency.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Combinational truth table; decoder implementation is not required of the reference, but every input combination is checked.
not_self_contain__Prob003_asynchronous_FIFO: Default parameters overridden to WIDTH=8, DEPTH=4; independent 10/14-time-unit clocks, two-flop Gray synchronization, registered RAM read, full/empty wrap and independent asynchronous resets checked.
not_self_contain__Prob004_synchronous_FIFO: WIDTH=8, DEPTH=4; asynchronous active-low pointer/count reset, synchronous RAM read, simultaneous read/write and full/empty backpressure checked.
not_self_contain__Prob005_8_bit_alu: Purely combinational four-operation ALU; subtraction is A plus bitwise-not B modulo 256, without carry-in.
not_self_contain__Prob006_cpu_top: Asynchronous active-low reset; independent reference/DUT memories model wait states and stores, compare bus high-Z behavior, WWD high-Z behavior, fetch timing and instruction count through ALU/load/store/branch/jump/halt programs.
self_contain__Prob000_Four-to-one_multiplexer: Purely combinational selection; all data/select combinations checked.
self_contain__Prob001_continuous_input_sequence_detect: Asynchronous active-low reset; match registers the comparison of the pre-edge shift register, adding one cycle of latency.
self_contain__Prob002_extraneous_items_sequence_detect: Asynchronous active-low reset; separately registered front/back checks are ANDed, with directed pattern and randomized stream checks.
self_contain__Prob003_non-overlapping_sequence_detect: Asynchronous active-low reset; fixed six-bit groups, one-cycle Moore match/not_match pulse on group completion, all 64 groups checked.
self_contain__Prob004_continuous_input_sequence_detect2: Asynchronous active-low reset; valid-only nonoverlapping Moore accept state, invalid accept cycle restarts detection.
self_contain__Prob005_signal_generator: Asynchronous active-low reset; mode changes preserve wave, square holds ten clocks per level, saw wraps at 20, triangle initially descends unless at zero, choice 3 holds.
self_contain__Prob006_data_serial-to-parallel_circuit: Asynchronous active-low reset clears all outputs; ready rises after release, accepted bits require valid and ready, first/last bits map to LSB/MSB.
self_contain__Prob007_data_accumulation_output: Asynchronous active-low reset; four-value running sums, first value restarts a group, output backpressure is the only input stall, full-throughput and stalls checked.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Asynchronous active-low reset; continuous 24-bit shift stream emits on valid counts 6/11/16 modulo 16 with the specified split-word concatenations.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Asynchronous active-low reset; groups of three bytes emit on bytes two and three without dropped bits, output holds between valid pulses.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Asynchronous active-low reset; byte pairs emit immediately after the second sampled byte, high byte first, valid pulses one cycle and data otherwise holds.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Purely combinational modular sum and carry; all 512 input combinations checked.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Asynchronous active-low reset; overlapping Moore accept state followed by a separately registered one-cycle flag.
self_contain__Prob013_least_common_multiple: Asynchronous active-low reset; subtractive GCD, zero-safe LCM, busy requests ignored, and dedicated Finish cycle pulses valid one edge after convergence.
self_contain__Prob014_sequence_generator: Asynchronous active-low reset; 001011 rotates MSB-first and registered data uses the pre-rotation MSB, fixing reset phase and extra latency.
self_contain__Prob015_vending_machine2: Asynchronous active-low reset; combinational dispense/change from previously accumulated amount, d1 priority over d2, purchase clears amount and ignores same-cycle coins.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Asynchronous active-low reset; posedge mod-7 counter with posedge/negedge phase registers ORed; sampled on both clock edges.
self_contain__Prob017_arbitrary_fractional_frequency_division: Asynchronous active-low reset; 87-period parity schedule with switch at counts 23/86, alternating 8/9 periods and four-cycle registered high phase.
self_contain__Prob020_write_state_machine_two_stage: Asynchronous active-low reset; Moore flag combinationally reflects current state S4 and is forced low during reset.
self_contain__Prob023_gray_code_counter: Asynchronous active-low reset; phase toggles every edge and Gray value advances only on alternate edges, covering full 16-state sequence.
self_contain__Prob024_multiplication_and_bitwise_operations: Purely combinational unsigned 8-by-16-bit multiplication by 251; all 256 inputs checked.
self_contain__Prob025_pulse_synchronization_circuit: Independent 10:1 clocks and asynchronous active-low reset; every high fast edge toggles, two slow synchronizers plus delayed XOR set exact output timing.
self_contain__Prob026_simple_stopwatch: Asynchronous active-low reset; first active edge makes second 1, rollover 60 to 1 increments minute, all counting freezes at minute 60.
self_contain__Prob027_settable_counter: Asynchronous active-low reset; internal hexadecimal count increments/loads, number and zero are one-edge-delayed registered copies, reset zero is exceptionally 0.
self_contain__Prob028_up_and_down_counter: Asynchronous active-low reset; decimal wrap 9-to-0/0-to-9 and zero registers the pre-edge number==0 condition.
self_contain__Prob030_simple_implementation_RAM: Asynchronous active-low reset clears all eight entries and read_data; synchronous read holds when disabled, out-of-range reads return zero and writes are ignored.
self_contain__Prob031_johnson_counter: Asynchronous active-low reset; right shift with inverted LSB feedback gives the specified eight-state sequence.
self_contain__Prob032_pipeline_multiplier: Asynchronous active-low reset; exactly two registered stages using partial products, accepting new operands every edge.
self_contain__Prob033_traffic_lights: Asynchronous active-low reset; uses the explicit startup and direct light-register behavior (red at third edge, 10/60/5 countdowns), with pass_request clamping green time above 10.
self_contain__Prob034_gaming_machine_billing_program: Asynchronous active-low reset; charging has priority over deduction, insufficient balance holds, warnings register pre-edge remain with current boost mode.
