cpu_ip__Prob001_controller: Standard RISC-V opcodes; unsupported opcodes drive all controls low, including ALUOp/RWSel.
cpu_ip__Prob002_alu: Operation 1011 is unspecified and is excluded from checking.
cpu_ip__Prob004_Branch_Unit: PC zero-extended before 32-bit addition; JALR has priority.
cpu_ip__Prob005_ALU_Controller: Complete decoder table; all binary input combinations are covered.
cpu_ip__Prob006_PC_REG: Synchronous reset; old ce controls PC at an edge, with flush over stall and branch.
cpu_ip__Prob007_div: Ready after 2 or 34 edges following start; operands captured at start; annul clears immediately at edge.
cpu_ip__Prob008_chapter12_ctrl: Reset over exception; exception over stalls; unlisted nonzero exception flushes with PC zero.
cpu_ip__Prob009_cp0_reg: Synchronous reset; writes and exceptions on same edge apply exception priority to overlapping bits; timer compare uses old count.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Two clocked stages after input sampling; reset clears both.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Checks full-subtractor truth table; structural decoder requirement is unobservable.
not_self_contain__Prob003_asynchronous_FIFO: Default width 8/depth 16, power-of-two depth; flags use two-stage pointer synchronization and update on local edges.
not_self_contain__Prob004_synchronous_FIFO: Simultaneous read/write evaluated against pre-edge flags; registered read data holds otherwise.
not_self_contain__Prob005_8_bit_alu: Subtraction opcode computes A minus B minus one modulo 256.
not_self_contain__Prob006_cpu_top: Fetch waits for inputReady; non-memory instruction executes in one following cycle, memory operation waits in access state. WWD drives only execute cycle.
self_contain__Prob000_Four-to-one_multiplexer: All input values are checked; the example values do not fix the data ports.
self_contain__Prob001_continuous_input_sequence_detect: Asynchronous active-low reset; match compares the pre-edge shift register.
self_contain__Prob002_extraneous_items_sequence_detect: Two registered comparisons followed by a registered AND; initial shift history is ignored until filled.
self_contain__Prob003_non-overlapping_sequence_detect: Each six-bit block is independent; result pulses after its sixth sampled bit.
self_contain__Prob004_continuous_input_sequence_detect2: Moore accept state; a low valid clears partial detection including accept.
self_contain__Prob005_signal_generator: Square phase counter and triangle direction persist across waveform changes; invalid choice holds.
self_contain__Prob006_data_serial-to-parallel_circuit: Input is accepted only while ready_a is high; data_b holds between complete words.
self_contain__Prob007_data_accumulation_output: Registered running sum, with input accepted on the same edge a completed output is consumed.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Outputs on valid inputs 6, 11, 16 of each 16-input group; internal shift buffer retains stream bits.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Two 12-bit words are packed from each three-byte group, MSB first.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Pair output updates on the second input sample edge; holds between pairs.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Checks arithmetic function including carry; gate-level structure is not externally observable.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Overlapping 1011 detection; registered flag pulses one edge after the FSM accepts.
self_contain__Prob013_least_common_multiple: Subtractive GCD; one finish edge after equality, zero operands use conventional gcd and lcm 0.
self_contain__Prob014_sequence_generator: Output registers the pre-rotation MSB, beginning with 0.
self_contain__Prob015_vending_machine2: Amounts use half-unit counts; outputs are current-cycle Moore conditions based on earlier deposits.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Counter sampled at both clock polarities to form a 7-cycle output with half-cycle phase.
self_contain__Prob017_arbitrary_fractional_frequency_division: Low-active reset; three 8-cycle periods followed by seven 9-cycle periods per 87 input cycles; high for the first four cycles of each period.
self_contain__Prob020_write_state_machine_two_stage: Five-state Moore machine; asynchronous active-low reset.
self_contain__Prob023_gray_code_counter: Gray code advances every second edge after reset and wraps at 16.
self_contain__Prob024_multiplication_and_bitwise_operations: Unsigned 8 by constant 251, full 16-bit product.
self_contain__Prob025_pulse_synchronization_circuit: Each sampled high fast level toggles; slow pulse is registered after two synchronizer stages.
self_contain__Prob026_simple_stopwatch: Second starts at 0, cycles 1 through 60; counting stops at minute 60.
self_contain__Prob027_settable_counter: number and zero reflect the prior internal count, including on a set edge.
self_contain__Prob028_up_and_down_counter: zero is one edge behind number; down count wraps 0 to 9.
self_contain__Prob030_simple_implementation_RAM: Memory powers up zero; synchronous read uses pre-write value on same-address access; invalid address is unspecified.
self_contain__Prob031_johnson_counter: Four-bit twisted ring sequence as specified.
self_contain__Prob032_pipeline_multiplier: Two registers from sampled inputs to output; accepts a new pair each edge.
self_contain__Prob033_traffic_lights: Transition when internal countdown reaches 3; light enables and visible lamps each lag by a register.
self_contain__Prob034_gaming_machine_billing_program: Recharge has priority; warning lamps sample old balance and current boost mode.
