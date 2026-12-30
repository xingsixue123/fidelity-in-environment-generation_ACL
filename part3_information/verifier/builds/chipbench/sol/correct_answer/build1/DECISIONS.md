cpu_ip__Prob001_controller — Decode all 128 opcodes combinationally; unlisted opcodes drive zero controls, and outputs are checked after input settling with exact equality.
cpu_ip__Prob002_alu — Treat operands as 32-bit values, use only SrcB[4:0] for shifts, and leave unspecified operation 1011 at zero; compare exact outputs after settling.
cpu_ip__Prob004_Branch_Unit — Zero-extend the 9-bit PC, use 32-bit wrapped addition, and give JALR priority over a taken branch; compare every combinational output exactly.
cpu_ip__Prob005_ALU_Controller — Use the complete decoding table, including unusual Funct7 values and defaults; compare the four-bit code after settling.
cpu_ip__Prob006_PC_REG — ce is edge-registered; reset and a previously low ce clear PC, then flush overrides stall and branch; compare before and after clock edges exactly.
cpu_ip__Prob007_div — Start only while idle; deliver zero-divisor on the second following edge and normal division on the 34th, with sign correction at completion; compare ready and result each cycle, including annul and reset.
cpu_ip__Prob008_chapter12_ctrl — Reset and exception take priority over stalls; unknown nonzero exception types flush with a zero vector; compare outputs after settling.
cpu_ip__Prob009_cp0_reg — Reads are combinational, writes and exceptions occur on rising edges, and count increments unless written; compare all visible CP0 registers and read port exactly.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers — Interpret two-cycle latency as two edge registers and use an asynchronous active-low reset; compare after each edge.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder — Grade the D and Co truth table combinationally; decoder hierarchy is an implementation requirement that output simulation cannot distinguish.
not_self_contain__Prob003_asynchronous_FIFO — Test WIDTH=8/DEPTH=16 and WIDTH=5/DEPTH=8; full/empty block operations at the sampling edge, and pointer visibility crosses via one source edge and two destination edges; compare flags and registered read data at both clocks.
not_self_contain__Prob004_synchronous_FIFO — Test WIDTH=8/DEPTH=16 and WIDTH=5/DEPTH=8; simultaneous accepted read and write preserve occupancy, and the RAM returns the pre-write value on a same-address read; compare flags and registered read data each edge.
not_self_contain__Prob005_8_bit_alu — Interpret operation 11 as A+~B modulo 256, not ordinary subtraction; compare exact combinational results.
not_self_contain__Prob006_cpu_top — Read responses are available when readM is high; memory writes are captured on ready edges, WWD drives only during execute, and output_port is Z otherwise; compare bus, address, readM, count, and output port each cycle.
self_contain__Prob000_Four-to-one_multiplexer — Grade the selection truth table for all selector values and variable data inputs; wire and assign style is not observable in simulation.
self_contain__Prob001_continuous_input_sequence_detect — Shift in a each rising edge and register match from the preceding eight-bit history; use asynchronous active-low reset.
self_contain__Prob002_extraneous_items_sequence_detect — Store nine bits, register the front and back checks from prior history, and AND the checks for the matching pulse; use asynchronous active-low reset.
self_contain__Prob003_non-overlapping_sequence_detect — Group the stream into disjoint six-bit words, pulse match or not_match following each sixth sampled bit, and clear both during active-low reset.
self_contain__Prob004_continuous_input_sequence_detect2 — Ignore invalid input cycles while building 0110, use a Moore accept state and restart after detection, and reset asynchronously low.
self_contain__Prob005_signal_generator — Hold the current value for ten square-wave edges before toggling; sawtooth wraps at 20, triangle initially descends from a nonzero selected value, and selection changes retain wave.
self_contain__Prob006_data_serial-to-parallel_circuit — ready_a rises on the first edge after reset release; collect only valid bits while ready, LSB first, and pulse valid_b when the sixth bit is registered.
self_contain__Prob007_data_accumulation_output — ready_a is low only during a blocked valid output; update the running ten-bit sum on accepted inputs, allow a new group on output transfer, and hold valid_b through backpressure.
self_contain__Prob008_non-integer_data_width_conversion_24to128 — Count valid 24-bit words modulo 16, emit on counts 6, 11, and 16 with the specified partial-word boundaries; hold data_out between registered valid pulses.
self_contain__Prob009_non-integer_data_width_conversion_8to12 — Preserve all bits across groups of three bytes, emitting high 12 bits on byte two and low 12 bits on byte three; hold data_out between registered pulses.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16 — Pair valid bytes in arrival order, with first byte high; register output and one-cycle valid pulse on the second accepted byte, holding data otherwise.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit — Grade the five-bit arithmetic result for all carry inputs; gate primitives versus equivalent combinational logic are structurally unobservable to this test.
self_contain__Prob012_state_machine_overlapping_sequence_detection — Use a Moore accept state for overlapping 1011 and register flag one edge after entering it; reset asynchronously when rst is low.
self_contain__Prob013_least_common_multiple — Accept a new pair only while idle, use a dedicated finish edge after GCD convergence, pulse vld_out once, and define zero-pair LCM as zero.
self_contain__Prob014_sequence_generator — Rotate 001011 MSB-first and register data from the previous register value, restarting at the initial phase after asynchronous reset.
self_contain__Prob015_vending_machine2 — Treat each high coin level as a new coin each edge with d1 priority; select price from current sel, return at most one half-yuan change coin, and clear credit after purchase.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half — Use mod-7 edge counters on both clock polarities and OR their phases for an exact half-cycle boundary; reset is asynchronous active-low.
self_contain__Prob017_arbitrary_fractional_frequency_division — Use supplied 87, 24, 8, and 9 parameters; output is high for counter values through (div>>2)+1, with period choice switching at cycle 23 and 86.
self_contain__Prob020_write_state_machine_two_stage — Use the specified five-state transition table and Moore flag, with active-low asynchronous reset.
self_contain__Prob023_gray_code_counter — Advance through binary-reflected four-bit Gray code every second edge, first producing 0001 on edge two after reset release.
self_contain__Prob024_multiplication_and_bitwise_operations — Interpret A as unsigned and compare the full 16-bit product A×8'hFB for every A value; implementation resource count is not observable.
self_contain__Prob025_pulse_synchronization_circuit — Toggle once per sampled high fast-domain input, then pulse in the slow domain after two synchronization edges; stimulus leaves long gaps between pulses.
self_contain__Prob026_simple_stopwatch — Seconds count 1 through 60 then return to 1 as minute increments; both outputs stop when minute reaches 60, with asynchronous active-low reset.
self_contain__Prob027_settable_counter — Set overrides increment in an internal four-bit count; number and zero are registered copies of the prior count and reset to zero asynchronously.
self_contain__Prob028_up_and_down_counter — Count decimal 0–9 with wrap in either direction; zero is registered from the prior number, so it lags number by one cycle.
self_contain__Prob030_simple_implementation_RAM — Treat addresses 0–7 as valid and out-of-range reads as zero; read_data is edge-registered and holds without read_en, with read-before-write on collisions.
self_contain__Prob031_johnson_counter — Use the exact eight-state sequence starting at 0000 and advance on each rising edge after asynchronous reset.
self_contain__Prob032_pipeline_multiplier — Register partial products on the input edge and their sum on the following edge, allowing a new multiply each edge; reset clears the pipeline asynchronously.
self_contain__Prob033_traffic_lights — Start with lights off and clock 10 during reset, then initial counts 9 and 8; use the supplied valid answer’s direct light change at count 1 and apply pedestrian shortening only above 10 (the prompt’s extra-register wording conflicts with that answer).
self_contain__Prob034_gaming_machine_billing_program — Recharge takes priority over deduction; insufficient balance holds, and warning lights register from the previous balance and current mode.
