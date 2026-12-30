cpu_ip__Prob001_controller — Combinational decode; exercise the standard instruction opcodes and compare all control bits after settling; unspecified opcodes follow the decoder default.
cpu_ip__Prob002_alu — Combinational 32-bit wraparound arithmetic; shifts use five low bits; signed comparisons and arithmetic shifts use two's-complement interpretation; compare exact bits.
cpu_ip__Prob004_Branch_Unit — Zero-extend the 9-bit PC, add modulo 2^32, and give JALR priority over a taken branch; compare after input changes.
cpu_ip__Prob005_ALU_Controller — Decode all ALUOp/Funct3/Funct7 cases exactly as tabulated, including fallback rows; compare after settling.
cpu_ip__Prob006_PC_REG — `ce` updates on rising edges; a disabled `ce` clears PC at the next edge; flush overrides stall and branch; compare before and after edges.
cpu_ip__Prob007_div — Synchronous active-high reset; ready rises two edges after zero-divisor start or 34 edges after normal start; operands stay stable through completion, an annulled operation is cancelled, sign correction uses the inputs at the ready edge, and outputs clear when ready clears.
cpu_ip__Prob008_chapter12_ctrl — Combinational reset and exception priority over stalls; among stall requests memory has highest priority; compare all outputs after settling.
cpu_ip__Prob009_cp0_reg — Asynchronous read with synchronous active-high reset and writes; compare the named register outputs, read mux, interrupt bit, exception effects, and count on both sides of edges.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers — Unsigned minimum sampled into a two-register pipeline; asynchronous low reset clears both stages; the supplied `slave_mod` interface is available to candidates.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder — Compare the difference and borrow for all input triples as combinational signals; no structural constraint beyond the interface is scored.
not_self_contain__Prob003_asynchronous_FIFO — Use the provided dual-port RAM interface, separate write/read clocks and resets, and compare full, empty, and registered read data across both clock domains.
not_self_contain__Prob004_synchronous_FIFO — Use the provided dual-port RAM interface; sample full, empty, and read data around rising edges, including simultaneous requests.
not_self_contain__Prob005_8_bit_alu — Compare all four combinational operations at the declared 8-bit width, with arithmetic wrapping at 8 bits.
not_self_contain__Prob006_cpu_top — Drive an instruction stream on the bidirectional memory bus; compare PC address, read control, instruction count, output port, and bus value, including high-impedance cycles.
self_contain__Prob000_Four-to-one_multiplexer — Combinational 2-bit selection with all selectors and varying data values; compare exact output bits after settling.
self_contain__Prob001_continuous_input_sequence_detect — Shift one bit per rising edge, then register the comparison with `01110001` one edge later; asynchronous low reset clears both state and match.
self_contain__Prob002_extraneous_items_sequence_detect — Match `011XXX110` with any middle bits and the stated two-edge output latency; asynchronous low reset clears partial matches.
self_contain__Prob003_non-overlapping_sequence_detect — Partition the stream into six-bit groups; pulse match or not_match only after each completed group, with no overlap.
self_contain__Prob004_continuous_input_sequence_detect2 — Ignore invalid bits; use the dedicated Moore accept state for `0110`, with nonoverlapping detections and asynchronous low reset.
self_contain__Prob005_signal_generator — Compare continuous square, sawtooth, and triangular runs and mode changes; preserve the current wave value on selection changes and use the specified reset value.
self_contain__Prob006_data_serial-to-parallel_circuit — Accept bits only when valid and ready; output bit 0 first, register the six-bit word and one-cycle valid pulse on the sixth accepted bit.
self_contain__Prob007_data_accumulation_output — Group four accepted 8-bit values, retain running 10-bit sum, and honor downstream backpressure; compare handshake flags and data each cycle.
self_contain__Prob008_non-integer_data_width_conversion_24to128 — Pack valid 24-bit inputs across 128-bit boundaries, producing registered words on valid-input counts 6, 11, and 16 modulo 16; compare held data too.
self_contain__Prob009_non-integer_data_width_conversion_8to12 — Pack each three valid bytes into two 12-bit words with the stated nibble order; valid pulses only for completed words.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16 — Pack each pair of valid bytes high byte first; register the output and hold it between one-cycle valid pulses.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit — Check the four sum bits and carry-out for 4-bit addition with carry-in, including wraparound.
self_contain__Prob012_state_machine_overlapping_sequence_detection — Interpret `rst` as asynchronous active-low and compare the registered state-machine flag after each edge.
self_contain__Prob013_least_common_multiple — Accept operands when vld_in is high in the idle state; compare reported greatest common divisor, least common multiple, and result-valid timing exactly, including zero operands.
self_contain__Prob014_sequence_generator — Compare the reset seed and every subsequent bit of the repeating sequence after rising edges; asynchronous active-low reset restarts the sequence.
self_contain__Prob015_vending_machine2 — Interpret `rst` as asynchronous active-low; compare coin and selection response as registered outputs through multiple purchases.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half — Interpret `rst` as active-low; compare both half-cycle phases of the mod-7 divider, including the negedge-generated phase.
self_contain__Prob017_arbitrary_fractional_frequency_division — Interpret `rst` as active-low; use the stated 8/9-period parity switch points and compare the output phase at both clock levels.
self_contain__Prob020_write_state_machine_two_stage — Interpret `rst` as asynchronous active-low; compare the Moore flag from the current state, including immediately on reset.
self_contain__Prob023_gray_code_counter — Compare the Gray sequence every cycle and at the rising-edge inactive region, retaining the prompt's immediate edge timing for the output transition.
self_contain__Prob024_multiplication_and_bitwise_operations — Combinational unsigned multiplication by 0xFB, truncated to the specified 16 output bits.
self_contain__Prob025_pulse_synchronization_circuit — Use a 10:1 fast-to-slow clock ratio and widely spaced one-fast-cycle input pulses; compare the synchronized one-slow-cycle pulse at both clock phases.
self_contain__Prob026_simple_stopwatch — Asynchronous low reset; seconds run 1 through 60, minutes stop at 60, with exact registered values on each edge.
self_contain__Prob027_settable_counter — Apply set or increment to an internal hexadecimal count; number is its one-cycle-delayed copy and zero is derived from that delayed value.
self_contain__Prob028_up_and_down_counter — Use decimal modulo-10 up/down count and register zero from the previous number value, so zero trails a displayed zero by one cycle.
self_contain__Prob030_simple_implementation_RAM — Restrict reads/writes to eight valid addresses; read data is registered, holds when read_en is low, and resets asynchronously to zero.
self_contain__Prob031_johnson_counter — Compare the specified eight-state Johnson sequence after each rising edge and the asynchronous all-zero reset.
self_contain__Prob032_pipeline_multiplier — Compare unsigned 4×4 products with exactly two register stages and one result per clock after pipeline fill.
self_contain__Prob033_traffic_lights — Check the reset-off startup, count reloads, pedestrian shortening, and two-register delay from state/counter to displayed lights.
self_contain__Prob034_gaming_machine_billing_program — Charge takes priority over deduction; balance wraps to its 10-bit width on addition, while yellow/red warnings use the prior registered balance.
