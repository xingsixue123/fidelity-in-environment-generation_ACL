cpu_ip__Prob001_controller: Combinational decode; reference defaults unsupported opcodes to zero, while the test checks only ALUSrc for those opcodes.
cpu_ip__Prob002_alu: Combinational 32-bit modulo arithmetic; shift amount uses SrcB[4:0]; unspecified operation 1011 is left unchecked.
cpu_ip__Prob004_Branch_Unit: Combinational PC zero extension and 32-bit wrap; JalrSel takes priority.
cpu_ip__Prob005_ALU_Controller: Combinational decode including all Funct3/Funct7 combinations.
cpu_ip__Prob006_PC_REG: Synchronous active-high reset; ce is registered and pc clears while the previous ce is low; flush precedes stall.
cpu_ip__Prob007_div: Synchronous active-high reset; results held while start stays high and suppressed while not ready; zero-divisor and normal timing follow the supplied answer.
cpu_ip__Prob008_chapter12_ctrl: Combinational exception priority, then MEM/EX/ID/IF stalls; unsupported exceptions flush to PC zero.
cpu_ip__Prob009_cp0_reg: Synchronous active-high reset; register read is combinational; timer comparison uses pre-edge count and compare.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Asynchronous reset; inputs are registered before minimum is registered, giving two edges of latency.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Check subtractor truth table; internal decoder implementation is not observable.
not_self_contain__Prob003_asynchronous_FIFO: Check WIDTH/DEPTH 8/16 and 5/8 with independent clocks; RAM output is checked after accepted reads; full/empty include specified pointer synchronization delay.
not_self_contain__Prob004_synchronous_FIFO: Check WIDTH/DEPTH 8/16 and 5/8; simultaneous read/write preserves occupancy; RAM read is registered and checked after accepted reads.
not_self_contain__Prob005_8_bit_alu: Combinational A+~B wraps modulo 256.
not_self_contain__Prob006_cpu_top: Run an arithmetic, memory, branch and jump instruction ROM with ready stalls and a writable memory word; compare tri-state bus, address, instruction count and WWD output each half cycle.
self_contain__Prob000_Four-to-one_multiplexer: Check selection after combinational settling for changing data inputs.
self_contain__Prob001_continuous_input_sequence_detect: Match compares pre-edge shift register and is registered one extra edge.
self_contain__Prob002_extraneous_items_sequence_detect: Match is AND of registered front/back checks of the pre-edge 9-bit shift register.
self_contain__Prob003_non-overlapping_sequence_detect: Six-bit fixed groups; Moore match/not_match pulse after completing each group, including early mismatches.
self_contain__Prob004_continuous_input_sequence_detect2: Only valid bits advance the detector; accept state is Moore; invalid during accept restarts detection.
self_contain__Prob005_signal_generator: Wave choice changes retain wave; square holds ten clocks per half; triangle counts down from retained nonzero value.
self_contain__Prob006_data_serial-to-parallel_circuit: Ready rises on first edge after reset; accepted bits pack LSB first; valid_b pulses at sixth bit edge.
self_contain__Prob007_data_accumulation_output: Running sum is observable after each accepted beat; ready_a drops only during output backpressure.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Valid outputs at counts 6,11,16 with bit slicing from continuous 24-bit stream.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Three input bytes make two outputs; data_out holds between valid pulses.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Pairs of valid bytes produce a registered output at the second accepted edge.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Check arithmetic carry and sum, not gate topology.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Active-low asynchronous rst; registered flag appears one edge after accept state.
self_contain__Prob013_least_common_multiple: Subtractive GCD with separate finish cycle; zero operands use nonzero GCD and LCM zero; input requests are spaced so each finishes; result data is checked when valid.
self_contain__Prob014_sequence_generator: Reset initializes rotating 001011 register; output is registered previous MSB.
self_contain__Prob015_vending_machine2: Level coins with d1 priority; purchase is combinational from prior amount and current sel; one change coin maximum.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Compare both clock edges to resolve mod-7 half-cycle duty and phase.
self_contain__Prob017_arbitrary_fractional_frequency_division: Check default divider parameters, exact reset phase and parity switch points.
self_contain__Prob020_write_state_machine_two_stage: Asynchronous active-low reset; flag is combinational Moore function of state.
self_contain__Prob023_gray_code_counter: Gray count advances every second edge, first change on second edge after reset.
self_contain__Prob024_multiplication_and_bitwise_operations: Check full 16-bit product of unsigned A and 0xFB.
self_contain__Prob025_pulse_synchronization_circuit: Fast level samples toggle a flag; slow two-stage synchronization and one-cycle pulse checked at both clocks.
self_contain__Prob026_simple_stopwatch: Seconds run 1..60; minute 60 freezes both counters; asynchronous reset.
self_contain__Prob027_settable_counter: Registered number/zero reflect pre-edge internal count, one edge behind set/increment.
self_contain__Prob028_up_and_down_counter: Decimal wrap and zero registered from previous number.
self_contain__Prob030_simple_implementation_RAM: Synchronous read uses pre-write memory on same-address collision; invalid addresses read zero and writes ignored.
self_contain__Prob031_johnson_counter: Exact eight-state sequence with asynchronous reset.
self_contain__Prob032_pipeline_multiplier: Two registered stages, one new input every edge.
self_contain__Prob033_traffic_lights: Initial two dark edges; counter/state/light pipeline and green request shortening checked cycle by cycle.
self_contain__Prob034_gaming_machine_billing_program: Set takes priority over deduction; warnings register prior balance, with boost-specific threshold.
