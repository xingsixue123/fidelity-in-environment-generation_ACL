cpu_ip__Prob001_controller: Nine listed RV32I opcode classes; all unlisted opcodes decode to zero.
cpu_ip__Prob002_alu: Operation eleven is excluded; shifts use low five bits.
cpu_ip__Prob004_Branch_Unit: JALR has target priority over conditional branch.
cpu_ip__Prob005_ALU_Controller: Exact ALUOp/Funct table, including nonstandard Funct7 values.
cpu_ip__Prob006_PC_REG: ce is registered; flush precedes stall, which precedes branch.
cpu_ip__Prob007_div: Start magnitudes are captured; sign correction uses operands at the edge before ready; abort and held result are checked.
cpu_ip__Prob008_chapter12_ctrl: Memory stall has highest request priority; the bench skips new_pc during a stall.
cpu_ip__Prob009_cp0_reg: Synchronous reset; exception overrides overlapping writes; IP updated every edge. Stimulus keeps int zero and avoids same-edge conflicts.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Minimum of unsigned inputs appears on second edge.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Only subtractor I/O is compared; decoder_38 must compile, and all eight binary inputs are covered.
not_self_contain__Prob003_asynchronous_FIFO: Binary pointer is Gray registered one local edge later, then crosses two destination flip-flops; flags follow sync pointers.
not_self_contain__Prob004_synchronous_FIFO: Combinational flags follow pointers at depths 4, 16 and 32; full writes and empty reads are ignored even with opposite operation.
not_self_contain__Prob005_8_bit_alu: Subtract operation is A plus bitwise complement of B; four provided ALU helper modules must compile.
not_self_contain__Prob006_cpu_top: Fetch waits for inputReady; execute occupies next cycle; program explicitly executes ADI LHI ORI ADD SUB ORR WWD BEQ JMP; provided Control, RF and ALU modules must compile.
self_contain__Prob000_Four-to-one_multiplexer: All data inputs vary independently; combinational output.
self_contain__Prob001_continuous_input_sequence_detect: Registered match checks the previous 8-bit shift value.
self_contain__Prob002_extraneous_items_sequence_detect: Front and back checks are registered, then AND is registered one cycle later.
self_contain__Prob003_non-overlapping_sequence_detect: Six nonoverlapping sampled bits form each group; completion flags pulse after bit six.
self_contain__Prob004_continuous_input_sequence_detect2: Accept state reuses a valid zero as the first bit of the next detection.
self_contain__Prob005_signal_generator: Wave choice changes the update rule without clearing wave; square counts ten consecutive selected edges and triangle starts downward.
self_contain__Prob006_data_serial-to-parallel_circuit: ready_a first rises at the release edge; bit order is first input at bit zero.
self_contain__Prob007_data_accumulation_output: A consumed result permits accepting the next group on the same edge; running sum is visible.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Sixth, eleventh, sixteenth valid input emit 128-bit windows; invalid cycles hold data.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Three bytes yield two consecutive 12-bit words; output holds between words.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: One register stage after second byte; held output during invalid cycles.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Functional addition, including carry out, is checked exhaustively.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Moore accept state followed by registered flag; prefix fallback preserves overlap.
self_contain__Prob013_least_common_multiple: One subtraction per edge; equality detection then Finish output pulse; zero accepted requests excluded.
self_contain__Prob014_sequence_generator: Output register observes pre-rotation MSB; reset phase fixed.
self_contain__Prob015_vending_machine2: Coin levels sampled each edge, d1 wins simultaneous coin inputs; vend uses accumulated amount before next edge.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Counter phase is reset to zero; high begins on falling edge at count three.
self_contain__Prob017_arbitrary_fractional_frequency_division: High for four source edges per period; period selection changes at cycle counters 23 and 86.
self_contain__Prob020_write_state_machine_two_stage: State advances on one and holds on zero until S4.
self_contain__Prob023_gray_code_counter: Gray value advances every second rising edge.
self_contain__Prob024_multiplication_and_bitwise_operations: Full 16-bit unsigned product.
self_contain__Prob025_pulse_synchronization_circuit: Pulse occurs after two slow synchronizer edges; fast input is sampled as a level.
self_contain__Prob026_simple_stopwatch: At minute sixty, second remains one until reset.
self_contain__Prob027_settable_counter: number and zero lag the internal counter by one edge.
self_contain__Prob028_up_and_down_counter: zero samples the old number, including the first edge after reset.
self_contain__Prob030_simple_implementation_RAM: Read returns old contents on same-address write; reset clears only read_data.
self_contain__Prob031_johnson_counter: Johnson sequence starts 0000,1000 and repeats after eight edges.
self_contain__Prob032_pipeline_multiplier: Two clocked stages, output zero at first edge after release.
self_contain__Prob033_traffic_lights: Transitions evaluated at count three; enable and lamps add two register stages; green request clamps to ten.
self_contain__Prob034_gaming_machine_billing_program: Charging takes priority; ten-bit wrap; warning flags sample prior balance and current boost.
