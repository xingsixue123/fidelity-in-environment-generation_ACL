cpu_ip__Prob001_controller: Decode all 128 opcodes at time 0; exact specified RISC-V opcodes get the listed controls and every other opcode defaults to 0.
cpu_ip__Prob002_alu: Exhaust all 16 operations with random and boundary operands; only Operation codes 1010 and 1111 are always-true, while 1011 defaults to X and is not sampled.
cpu_ip__Prob004_Branch_Unit: Evaluate combinational outputs after one delta; JALR has priority over Branch, and neither condition selects 0 for BrPC/PcSel.
cpu_ip__Prob005_ALU_Controller: Exhaust ALUOp/Funct3/Funct7; unspecified ALUOp 11 is not sampled, and every stated any-entry case is checked for all Funct7 values.
cpu_ip__Prob006_PC_REG: Use active-high synchronous reset, initialize ce=0/pc=0, and give reset > flush > non-stalled branch > normal increment priority.
cpu_ip__Prob007_div: Test signed and unsigned operands including zero divisor and negatives; hold while start remains high and cancel immediately on annul, sampling ready and result every cycle.
cpu_ip__Prob008_chapter12_ctrl: Treat all outputs as combinational with reset and exceptions taking priority over stall requests; check stall/flush/new_pc for all exception vectors and random stall combinations.
cpu_ip__Prob009_cp0_reg: Use synchronous active-high reset, count every clock, write only the specified writable fields, update IP continuously, and sample all CP0 outputs and reads every cycle.
self_contain__Prob000_Four-to-one_multiplexer: Use the four specified waveform inputs plus all four select values and compare combinationally after one delta.
self_contain__Prob001_continuous_input_sequence_detect: Use asynchronous active-low reset and sample the specified one-cycle match latency on every random serial input.
self_contain__Prob002_extraneous_items_sequence_detect: Use a 9-bit shift register and sample the clarified two-cycle match latency over random streams.
self_contain__Prob003_non-overlapping_sequence_detect: Implement a Moore group detector; `not_match` uses an auxiliary state and both outputs are low during reset.
self_contain__Prob004_continuous_input_sequence_detect2: Use the provided Moore state table; invalid `data_valid` returns to the initial state and overlap is not accepted after E.
self_contain__Prob005_signal_generator: Implement triangle/sawtooth from the current wave value with one internal pipeline stage, ignoring wave_choice because its specified square-phase behavior is inconsistent with the no-restart clarification.
self_contain__Prob006_data_serial-to-parallel_circuit: Accept inputs only when ready_a is high; ready_a rises one cycle after reset and output valid is one cycle after the sixth accepted bit.
self_contain__Prob007_data_accumulation_output: Charge on valid && ready_a; ready_a is low during stalled valid output, output is registered from a pending result, and no input is dropped by backpressure.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Accumulate every valid 24-bit word modulo 16 and emit after the 16th valid input as clarified; intermediate 6th/11th emissions are not separately buffered.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Process groups of three bytes and emit two 12-bit words exactly as clarified; each valid pulse lasts one cycle.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Emit every valid byte pair on the next clock edge and hold output otherwise; reset clears output and discards a pending first byte.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Exhaust all 512 operand/carry cases and compare both sum and carry after combinational settling.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Use the specified overlapping Moore behavior with one registered detection stage; reset is asynchronous active-low.
self_contain__Prob013_least_common_multiple: For zero operands hold no valid output; for positive operands use iterative GCD reduction and pulse valid one cycle after equality, using LCM=(A/G)*B.
self_contain__Prob014_sequence_generator: Reset the rotating register to 001011 and sample the clarified one-cycle registered output phase.
self_contain__Prob015_vending_machine2: Treat coin inputs as levels with d1 taking priority over d2; use units of half-yuan, sell when the prior amount reaches price, return change in the same cycle, and reset amount after sale.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Follow the mod-7 posedge/negedge counter construction; compare the exact output phase after release.
self_contain__Prob017_arbitrary_fractional_frequency_division: Follow the clarified 8/9 period alternation, four-cycle high phase per divided period, and 24/87 parity switch points.
self_contain__Prob020_write_state_machine_two_stage: Use the provided state table and asynchronous active-low reset, sampling Moore output flag.
self_contain__Prob023_gray_code_counter: Increment the Gray count once every clock (which gives the stated first 0001 two edges after reset release) and compare full 4-bit Gray values.
self_contain__Prob024_multiplication_and_bitwise_operations: Exhaust all 256 inputs; B is combinational A*(251) with modular 16-bit truncation.
self_contain__Prob025_pulse_synchronization_circuit: Toggle on every fast-edge high data_in, synchronize with three slow flops, and generate a XOR pulse; sample slow outputs every fast cycle.
self_contain__Prob026_simple_stopwatch: Use 1..60 seconds and 0..60 minutes, pause exactly at minute=60, and compare both outputs every clock.
self_contain__Prob027_settable_counter: Maintain an internal hexadecimal count and register number/zero from it one cycle later; set has priority over increment.
self_contain__Prob028_up_and_down_counter: Use decimal wrap 9->0 up and 0->9 down and register the clarified one-cycle-later zero flag from the prior number.
self_contain__Prob030_simple_implementation_RAM: Model only addresses 0..7; writes have priority at the same edge, reads are synchronous, and reset clears read_data.
self_contain__Prob031_johnson_counter: Use the standard shift `{~Q[0],Q[3:1]}`, which matches the stated sequence, and sample every edge for 50 cycles.
self_contain__Prob032_pipeline_multiplier: Use exactly two registered stages; compare mul_out against the two-cycle-old product every clock.
self_contain__Prob033_traffic_lights: Implement the clarified double-registered lights and counter pipeline, including initial two off-clock edges before red.
self_contain__Prob034_gaming_machine_billing_program: Charging has priority and prevents deduction; registered warnings reflect the previous current balance exactly as clarified.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Use asynchronous reset and one pipeline stage after combinational minimum, yielding the specified two-cycle latency.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Exhaust all 8 A/B/Ci combinations; reference is Boolean, allowing any internally hierarchical candidate.
not_self_contain__Prob003_asynchronous_FIFO: Use 16x8 FIFO with asynchronous domain resets, Gray-coded pointers, and sample status/data on both clocks after random write/read bursts.
not_self_contain__Prob004_synchronous_FIFO: Use 16x8 FIFO, random simultaneous read/write enables, and compare flags and registered read data every cycle.
not_self_contain__Prob005_8_bit_alu: Exhaust 256 random cases per operation; operation 11 is A+~B modulo 256 exactly as specified.
not_self_contain__Prob006_cpu_top: Use a deterministic mixed-instruction program and randomized inputReady handshakes; compare PC-control-visible outputs each cycle while exercising fetch/load/store.
