cpu_ip__Prob001_controller — Combinational opcode decoding; exercise all standard RISC-V opcode classes using only specified opcode classes; exact output comparison after input settles.
cpu_ip__Prob002_alu — Combinational 32-bit wraparound arithmetic, five-bit shift amounts, signed comparisons only where specified; exact comparison after input settles.
cpu_ip__Prob004_Branch_Unit — Combinational zero-extended 9-bit PC and 32-bit wrapping targets; JALR has target priority; exact comparison after input settles.
cpu_ip__Prob005_ALU_Controller — Combinational decode including noncanonical Funct7 values and the stated default; exact comparison after input settles.
cpu_ip__Prob006_PC_REG — Synchronous active-high reset of ce, pc clearing when prior ce is low, flush before stall and branch; check after rising edges and between edges, exactly.
cpu_ip__Prob007_div — Synchronous reset, 34-edge normal and 2-edge zero-divisor completion, ready held until start falls, annul cancels; exact edge samples; unsigned MSB-set completed quotients and late sign-control changes are excluded because a supplied PASS model conflicts with the arithmetic specification.
cpu_ip__Prob008_chapter12_ctrl — Combinational reset, exception, then highest-priority stall request; include all named exception vectors; exact settled comparison.
cpu_ip__Prob009_cp0_reg — Synchronous reset and writes, asynchronous addressed read, exception and timer updates; exact comparison of named addresses before and after edges; overflow in a delay slot is excluded because two supplied PASS designs disagree on its EPC.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers — Unsigned minimum sampled then registered one more edge; asynchronous active-low reset; exact comparison after edges; testbench supplies slave_mod for the supplied PASS design (a candidate defining the same name would clash under the fixed harness).
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder — Purely combinational borrow and difference for all input triples; exact settled comparison.
not_self_contain__Prob003_asynchronous_FIFO — Separate write/read clocks and asynchronous domain resets; Gray-pointer synchronization delays and registered RAM reads; default 8×16 and 5×8 configurations; compare flags always and data once defined; testbench supplies dual_port_RAM.
not_self_contain__Prob004_synchronous_FIFO — One-clock FIFO with gated reads/writes at empty/full and registered RAM output; default 8×16 and 5×8 configurations; compare flags always and data once defined; testbench supplies dual_port_RAM.
not_self_contain__Prob005_8_bit_alu — Combinational 8-bit ALU operations modulo 256; exact settled comparison.
not_self_contain__Prob006_cpu_top — Active-low asynchronous reset, fetch/execute timing and tri-state bus; exercise a legal ADI, ORI, ADD, WWD and HLT program with variable memory ready; exact settled outputs including the bus.
self_contain__Prob000_Four-to-one_multiplexer — Combinational two-bit mux, all select values; exact settled comparison.
self_contain__Prob001_continuous_input_sequence_detect — Shift 01110001 MSB first; registered match uses the prior shift-register value, one extra edge; active-low reset checked at startup; exact settled comparison.
self_contain__Prob002_extraneous_items_sequence_detect — Check 011XXX110 in a continuous stream with two registered detection stages; asynchronous active-low reset checked at startup; exact settled comparison.
self_contain__Prob003_non-overlapping_sequence_detect — Process disjoint six-bit groups; Moore match/not_match pulse after the sixth bit; asynchronous active-low reset; exact settled comparison.
self_contain__Prob004_continuous_input_sequence_detect2 — Valid bits only, nonoverlapping 0110 detection with an accept state; active-low reset; exact settled comparison.
self_contain__Prob005_signal_generator — Retain waveform phase across selection changes; square 10/10, sawtooth 0..20, triangular initial downward phase; asynchronous active-low reset; exact edge comparison.
self_contain__Prob006_data_serial-to-parallel_circuit — Accept valid bits after ready rises, first bit to bit 0; pulse valid_b with the sixth bit; asynchronous active-low reset; exact edge comparison.
self_contain__Prob007_data_accumulation_output — Four accepted bytes per sum, ready_a low only under output backpressure, running sum visible after accepted inputs; active-low reset; exact edge comparison.
self_contain__Prob008_non-integer_data_width_conversion_24to128 — Shift each valid 24-bit word, emit on counts 6/11/16 with the specified boundary slices; asynchronous active-low reset; exact edge comparison.
self_contain__Prob009_non-integer_data_width_conversion_8to12 — Three valid bytes emit two 12-bit words on bytes 2 and 3; hold data between outputs; asynchronous active-low reset; exact edge comparison.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16 — Two valid bytes form {first,second} on the second input edge; hold data otherwise; asynchronous active-low reset; exact edge comparison.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit — Four-bit sum plus carry for both carry-in values; exhaustive exact combinational comparison.
self_contain__Prob012_state_machine_overlapping_sequence_detection — Overlapping 1011 accept state followed by a registered flag pulse one edge later; active-low reset; exact edge comparison.
self_contain__Prob013_least_common_multiple — Subtractive GCD with a dedicated finish cycle and one-cycle valid pulse; active-low reset, zero operands handled; check valid every edge and result only while valid, including zero and coprime inputs.
self_contain__Prob014_sequence_generator — Rotate 001011 MSB first and register output from the old bit 5; asynchronous active-low reset; exact edge comparison.
self_contain__Prob015_vending_machine2 — Count d1/d2 as levels with d1 priority; emit product and change together; active-low reset; exact edge comparison.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half — Divide-by-seven using posedge and negedge phases ORed for 50% duty; active-low reset; compare at settled half cycles exactly.
self_contain__Prob017_arbitrary_fractional_frequency_division — Alternate divide-by-eight and divide-by-nine periods with parity flips at cycle counts 23 and 86, high for four input cycles; active-low reset; exact settled comparison.
self_contain__Prob020_write_state_machine_two_stage — Moore five-state transition table with flag in S4; asynchronous active-low reset; exact edge comparison.
self_contain__Prob023_gray_code_counter — Counter advances every second clock and emits Gray code; asynchronous active-low reset; exact edge comparison.
self_contain__Prob024_multiplication_and_bitwise_operations — Pure combinational mapping from eight-bit A to sixteen-bit B; exhaustive exact settled comparison.
self_contain__Prob025_pulse_synchronization_circuit — Fast-to-slow pulse transfer across both clocks; asynchronous active-low reset; exact settled comparison.
self_contain__Prob026_simple_stopwatch — Seconds and minutes count with the specified 60-second rollover; asynchronous active-low reset; exact comparison over 4000 cycles.
self_contain__Prob027_settable_counter — Set/increment internal counter and register number/zero one further edge later; asynchronous active-low reset; exact edge comparison.
self_contain__Prob028_up_and_down_counter — Four-bit wraparound count; zero registers the previous number==0 test; asynchronous active-low reset; exact edge comparison.
self_contain__Prob030_simple_implementation_RAM — Eight legal addresses only; synchronous read of pre-write data, output hold without read enable, asynchronous active-low read-output reset; exact edge comparison.
self_contain__Prob031_johnson_counter — Eight-state twisted-ring sequence beginning 0000; asynchronous active-low reset; exact edge comparison.
self_contain__Prob032_pipeline_multiplier — Unsigned four-by-four product with two registered stages and one result per cycle; asynchronous active-low reset; exact edge comparison.
self_contain__Prob033_traffic_lights — Reset shows 10 and lamps off, red after three edges, 10/60/5 countdowns with green truncation to 10; asynchronous active-low reset; exact edge comparison.
self_contain__Prob034_gaming_machine_billing_program — Recharge takes priority over deduction, 10-bit balance wraps, warning lamps register predicates of prior balance; asynchronous active-low reset; exact edge comparison.
