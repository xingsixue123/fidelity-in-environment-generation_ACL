cpu_ip__Prob001_controller: Combinational decode using standard RISC-V opcodes; all outputs default to zero for unsupported opcodes; exhaustive opcode checks.
cpu_ip__Prob002_alu: Purely combinational; undefined operation 1011 returns zero; exhaustive operation and randomized operand checks.
cpu_ip__Prob004_Branch_Unit: Purely combinational; JALR has BrPC priority; Cur_PC is zero-extended and arithmetic wraps at 32 bits.
cpu_ip__Prob005_ALU_Controller: Purely combinational; exact table including nonstandard Funct7=other fallbacks; exhaustive decode checks.
cpu_ip__Prob006_PC_REG: Synchronous active-high reset controls ce; the old ce gates pc updates; flush overrides stall, then stall suppresses branch/increment.
cpu_ip__Prob007_div: Synchronous reset; completion at edge 34 (edge 2 for zero divisor); result is zero unless ready; ready/result hold until start drops; annul has priority.
cpu_ip__Prob008_chapter12_ctrl: Combinational; reset overrides all; exceptions override stalls; mem/ex/id/if priority is used; unrecognized nonzero exceptions flush with new_pc zero.
cpu_ip__Prob009_cp0_reg: Synchronous active-high reset; combinational reads; interrupt IP updates every active edge; CAUSE writable fields are [9:8] and [23:22]; writes precede exception overrides.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Two registered stages, asynchronous active-low reset, unsigned minimum; output is sampled after each edge.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Combinational full-subtractor truth table, including borrow; all eight input combinations checked.
not_self_contain__Prob003_asynchronous_FIFO: Default WIDTH=8, DEPTH=16; binary/Gray pointers, two synchronizer stages, registered flags, accepted-operation gating, and independent asynchronous resets.
not_self_contain__Prob004_synchronous_FIFO: Default WIDTH=8, DEPTH=16; registered read data and flags; operations are independently gated by pre-edge full/empty during simultaneous requests.
not_self_contain__Prob005_8_bit_alu: Purely combinational 8-bit modular arithmetic; opcode 11 is A+(~B), with randomized checks.
not_self_contain__Prob006_cpu_top: FSM fetch/execute/memory timing as stated; asynchronous reset starts fetch immediately on release; RWD waits for inputReady; SWD drives data; WWD is execute-only; HLT holds PC after incrementing num_inst; ENI/DSI have no externally visible interrupt effect.
self_contain__Prob000_Four-to-one_multiplexer: Purely combinational wire output; all select values with randomized data checked.
self_contain__Prob001_continuous_input_sequence_detect: Asynchronous active-low reset; match registers the comparison of the pre-edge shift register, adding one cycle beyond the shift.
self_contain__Prob002_extraneous_items_sequence_detect: Asynchronous reset; registered shift/front/back/match pipeline produces the specified two-edge detection latency.
self_contain__Prob003_non-overlapping_sequence_detect: Fixed six-bit groups; Moore accept/reject state pulses immediately after each sixth sampled bit and asynchronous reset gates both outputs low.
self_contain__Prob004_continuous_input_sequence_detect2: Valid bits stall the FSM; dedicated non-overlapping Moore accept state; an invalid accept cycle returns to the initial state.
self_contain__Prob005_signal_generator: Asynchronous reset; square counter starts with ten low clocks; saw/triangle continue from wave; triangle initially descends on selection; unsupported choice 3 holds wave.
self_contain__Prob006_data_serial-to-parallel_circuit: Asynchronous reset; ready registers high on first release edge; first accepted bit enters bit 0; sixth bit updates data and pulses valid.
self_contain__Prob007_data_accumulation_output: Asynchronous reset; combinational ready_a backpressure; valid holds until accepted; sum/output updates on each accepted input and every fourth input pulses/holds valid.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Continuous 128-bit shift history; modulo-16 input count; registered outputs on inputs 6/11/16 with exact boundary slices.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Three-byte groups produce registered outputs on bytes two and three; valid pulses and data otherwise holds; asynchronous reset.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: One registered packing stage; output appears after the edge accepting byte two, valid pulses, data holds; asynchronous reset discards pending data.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Purely combinational five-bit sum/carry behavior; exhaustive 512-vector check.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Asynchronous active-low reset; overlapping Moore FSM and separately registered flag provide the stated extra output cycle.
self_contain__Prob013_least_common_multiple: Iterative subtraction then dedicated Finish edge; one-cycle valid pulse; zero operands finish immediately with GCD equal to the nonzero operand and LCM zero.
self_contain__Prob014_sequence_generator: Asynchronous reset initializes 001011 and output zero; each edge outputs the old MSB then rotates left.
self_contain__Prob015_vending_machine2: Half-yuan amount units; asynchronous reset; d1 priority over d2; combinational selected dispensing/change from previously accumulated amount; coins ignored on dispense edges.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Asynchronous active-low reset; mod-7 positive-edge count and identical positive/negative-edge phase registers ORed as clarified.
self_contain__Prob017_arbitrary_fractional_frequency_division: Asynchronous active-low reset; 24 eight-cycle periods followed by 63 nine-cycle periods; registered output high for counts 0..3; period counter switches at 23 and 86.
self_contain__Prob020_write_state_machine_two_stage: Five-state Moore FSM; asynchronous active-low reset gates flag immediately; directed/random stream and reset checks.
self_contain__Prob023_gray_code_counter: Asynchronous active-low reset; phase toggle holds on first active edge and advances Gray code on every second edge.
self_contain__Prob024_multiplication_and_bitwise_operations: Unsigned 8-bit A times unsigned 0xFB with 16-bit result; all 256 values checked.
self_contain__Prob025_pulse_synchronization_circuit: Fast-edge toggle, three slow-edge flag history stages, combinational XOR of stages two/three; asynchronous reset gates output low.
self_contain__Prob026_simple_stopwatch: Asynchronous reset; first active edge produces second=1; minute increments when old second=60; both hold once minute is 60.
self_contain__Prob027_settable_counter: Internal counter plus registered number/zero stage; zero derives from old internal count and reset asynchronously forces all visible outputs zero.
self_contain__Prob028_up_and_down_counter: Decimal wrap at 0/9; asynchronous reset; zero registers the old number==0, hence lags the displayed zero by one edge.
self_contain__Prob030_simple_implementation_RAM: Eight entries use address low three bits; asynchronous reset clears memory/output; synchronous read holds when disabled; same-edge read/write returns old memory.
self_contain__Prob031_johnson_counter: Asynchronous reset; Q next is {~Q[0],Q[3:1]}, exactly matching the listed sequence.
self_contain__Prob032_pipeline_multiplier: Two registered stages (product stage then output), asynchronous active-low reset; randomized throughput/latency checks.
self_contain__Prob033_traffic_lights: Asynchronous reset; explicit two-edge startup; state changes at count 3 with two light-register stages; count reloads at 1 and pedestrian shortening has normal decrement priority exceptions.
self_contain__Prob034_gaming_machine_billing_program: Asynchronous reset; charging has priority over deduction; insufficient balance holds; yellow/red register old remain with current boost.
