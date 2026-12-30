cpu_ip__Prob001_controller: Combinational decode; all 128 opcodes checked, with unspecified opcodes producing the all-zero default controls.
cpu_ip__Prob002_alu: Purely combinational; operation 1011 defaults to zero, shifts use SrcB[4:0], and comparisons are exact 32-bit results.
cpu_ip__Prob004_Branch_Unit: Purely combinational; Cur_PC is zero-extended, JALR has target priority, and BrPC is zero when no transfer is taken.
cpu_ip__Prob005_ALU_Controller: Exhaustive combinational decode; unspecified ALUOp 10/Funct3 101 encodings return AND as tabulated.
cpu_ip__Prob006_PC_REG: Synchronous active-high reset; ce is registered, flush overrides stall, branch is gated by stall[0], and pc stays cleared for the first enabled cycle after reset.
cpu_ip__Prob007_div: Synchronous reset and cycle-exact iterative division; normal ready is the 34th edge after acceptance, divide-by-zero the 2nd, results clear outside READY, and annul/start withdrawal cancel as specified.
cpu_ip__Prob008_chapter12_ctrl: Purely combinational; reset and exceptions override stalls, memory has highest stall priority, and unknown nonzero exceptions flush with new_pc zero.
cpu_ip__Prob009_cp0_reg: Synchronous reset, combinational reads, count increment unless written, compare-write clears timer, CAUSE writes affect only bits 9:8 and 23:22, and exception/write ordering follows the supplied model.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Unsigned minimum with asynchronous active-low reset and exactly two register stages; directed and random streams check latency and reset.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Exhaustive combinational truth table; Co is borrow-out and decoder polarity is only an implementation detail.
not_self_contain__Prob003_asynchronous_FIFO: Depth 4/width 8 test of the parameterized model; independent asynchronous resets, two-flop Gray synchronization, registered RAM reads, and no full writes or empty reads.
not_self_contain__Prob004_synchronous_FIFO: Depth 4/width 8 test; asynchronous active-low reset, simultaneous read/write leaves count unchanged, full/empty block operations, and RAM read data holds without a read.
not_self_contain__Prob005_8_bit_alu: Purely combinational; opcode 11 is A plus bitwise-not B without a carry-in, modulo 256.
not_self_contain__Prob006_cpu_top: Cycle-accurate multicycle model; asynchronous reset, instruction and data waits use inputReady, branches use PC+immediate, WWD drives only in execute, otherwise the output port is high-Z.
self_contain__Prob000_Four-to-one_multiplexer: Purely combinational selection with arbitrary data values, not merely the constants shown in the prompt.
self_contain__Prob001_continuous_input_sequence_detect: Asynchronous active-low reset; shift register and registered match give one additional cycle of match latency.
self_contain__Prob002_extraneous_items_sequence_detect: Asynchronous reset; independent registered front/back predicates are ANDed, producing the clarified two-cycle detection latency.
self_contain__Prob003_non-overlapping_sequence_detect: Fixed six-bit groups, Moore combinational outputs during the completed-group state, exactly one match/not_match pulse per group, and reset gates both outputs.
self_contain__Prob004_continuous_input_sequence_detect2: Nonoverlapping 0110 Moore accept state; invalid cycles hold partial prefixes except in accept, where they restart detection.
self_contain__Prob005_signal_generator: Asynchronous reset; mode changes preserve wave, square holds ten clocks per level, saw wraps after 20, triangle starts downward on selection unless at zero, and mode 3 holds.
self_contain__Prob006_data_serial-to-parallel_circuit: Asynchronous reset; ready_a is registered, transfers require valid_a&&ready_a, first bit enters bit 0, and valid_b pulses on the sixth accepted bit.
self_contain__Prob007_data_accumulation_output: Asynchronous reset; backpressure is exactly valid_b&&!ready_b, sums update on accepted inputs, and a consumed output may be replaced without a bubble.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Continuous 24-bit stream with modulo-16 input count; outputs occur at inputs 6/11/16 using the clarified split-word boundaries, with registered one-cycle valid pulses.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Groups of three bytes produce two packed 12-bit outputs on the second and third accepted inputs; output data holds between pulses.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Asynchronous reset; pairs pack first byte high, valid_out pulses on the edge accepting byte two, and data_out otherwise holds.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Exhaustive 512-case combinational check including carry-in and carry-out; gate structure is not used to restrict functionally equivalent implementations.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Overlapping 1011 detector with asynchronous reset and a separate registered flag pulse after the Moore accept state.
self_contain__Prob013_least_common_multiple: Subtractive GCD with a dedicated finish cycle; zero operands return the nonzero GCD or zero when both are zero, LCM is zero for zero GCD, and valid pulses once.
self_contain__Prob014_sequence_generator: Asynchronous reset loads 001011; rotate-left state and separately registered MSB output fix the initial phase and one-cycle output lag.
self_contain__Prob015_vending_machine2: Amount uses half-yuan units, asynchronous active-low reset, d1 has priority over d2 as levels, purchase uses previously accumulated funds, and one change pulse accompanies dispensing.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Mod-7 posedge counter with posedge/negedge phase registers ORed together; outputs compared after both clock edges to check phase and duty cycle.
self_contain__Prob017_arbitrary_fractional_frequency_division: Registered output uses the pre-edge counter, high for four input cycles per divided period, and parity flips at cycle counts 23 and 86.
self_contain__Prob020_write_state_machine_two_stage: Asynchronous active-low reset to S0; combinational Moore flag follows current state and is explicitly gated low during reset.
self_contain__Prob023_gray_code_counter: Asynchronous reset; phase toggles every edge and Gray advances only when the old phase is one, so the first 0001 is on the second edge.
self_contain__Prob024_multiplication_and_bitwise_operations: Exhaustive unsigned 8-bit multiplication by 251 with 16-bit modular arithmetic.
self_contain__Prob025_pulse_synchronization_circuit: Independent 10:1 clocks, toggle on every high fast-edge sample, two slow synchronizers, and XOR-registered one-slow-cycle pulse; asynchronous reset.
self_contain__Prob026_simple_stopwatch: Asynchronous reset; seconds run 0,1,...,60,1 after release, minute increments on 60-to-1 wrap, and all counting stops at minute 60.
self_contain__Prob027_settable_counter: Internal hexadecimal count loads on set or increments; number and zero are registered from the old internal count, with zero forced low only by reset.
self_contain__Prob028_up_and_down_counter: Decimal wrap at 9/0, asynchronous reset, and zero registered from the pre-edge number so it trails a zero-valued cycle.
self_contain__Prob030_simple_implementation_RAM: Eight 4-bit entries asynchronously cleared; synchronous read holds when disabled, out-of-range reads return zero, out-of-range writes are ignored, and same-address read/write returns old data.
self_contain__Prob031_johnson_counter: Asynchronous reset and right shift with inverted LSB feedback, checked over repeated complete eight-state cycles.
self_contain__Prob032_pipeline_multiplier: Exactly two positive-edge register stages with asynchronous reset; exhaustive 256 unsigned operand pairs plus randomized reset checks.
self_contain__Prob033_traffic_lights: Uses the concrete cycle behavior of the supplied answer: two off countdown edges, red on the third, direct registered lights/countdown, terminal count 1 reload, and green request clamps counts above 10.
self_contain__Prob034_gaming_machine_billing_program: Asynchronous reset; charging has priority and wraps in 10 bits, deductions hold on insufficient funds, and warning registers use pre-edge remain with current boost.
