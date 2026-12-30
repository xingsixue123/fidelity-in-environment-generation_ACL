cpu_ip__Prob001_controller: Standard RISC-V opcodes are stimulated; unsupported opcodes default to zero controls but are not graded.
cpu_ip__Prob002_alu: Operation 11 is unspecified; sampled outputs for it are ignored.
cpu_ip__Prob004_Branch_Unit: Literal prompt behavior; compare every output after signal settling and across reset.
cpu_ip__Prob005_ALU_Controller: Literal prompt behavior; compare every output after signal settling and across reset.
cpu_ip__Prob006_PC_REG: ce is registered; PC uses the previous ce. Flush overrides stall, and stall overrides branch.
cpu_ip__Prob007_div: Operand magnitudes and division mode are captured on start; quotient/remainder signs are sampled on the edge immediately before ready rises. Zero divisor finishes after two later edges, regular division after 34; annul cancels only a pending calculation.
cpu_ip__Prob008_chapter12_ctrl: Any nonzero exception flushes; an unlisted exception vector defaults to zero.
cpu_ip__Prob009_cp0_reg: Synchronous register reset and same-cycle combinational read; exception updates override simultaneous writes to shared fields. CAUSE writable bits are IP[1:0] and IV/WP.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Two registers produce the specified two-edge latency; reset clears both.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Checks the full-subtractor truth table; hierarchy is not observable at the module interface.
not_self_contain__Prob003_asynchronous_FIFO: Default WIDTH=8 DEPTH=16. Flags compare local pointers against twice-synchronized remote pointers and update immediately after the second receiving-domain edge; read data is checked after an accepted read.
not_self_contain__Prob004_synchronous_FIFO: Accepted read is registered and only checked after a read; empty cannot be bypassed on simultaneous read/write. Full permits a replacement write if a read also occurs.
not_self_contain__Prob005_8_bit_alu: The subtract mode is A+~B modulo 256, without carry-in.
not_self_contain__Prob006_cpu_top: Fetch begins combinationally on reset release. Non-memory instructions execute for one cycle; memory transactions wait for inputReady. JAL saves PC+1 in R3; RWD samples data. Halt stops fetch.
self_contain__Prob000_Four-to-one_multiplexer: All four data ports are variable; example values are illustrative.
self_contain__Prob001_continuous_input_sequence_detect: Registered match compares the prior shift register; asynchronous active-low reset.
self_contain__Prob002_extraneous_items_sequence_detect: Two registered comparisons followed by registered AND give the stated two-cycle detection delay from complete shift word.
self_contain__Prob003_non-overlapping_sequence_detect: Each six input bits form a disjoint group; outputs pulse after sampling the sixth bit.
self_contain__Prob004_continuous_input_sequence_detect2: Invalid input freezes partial progress, except accept state clears; detections do not overlap.
self_contain__Prob005_signal_generator: Square phase and triangular direction persist across mode changes; square first changes after ten selected edges.
self_contain__Prob006_data_serial-to-parallel_circuit: ready_a registers high on first edge after release; data_b holds between completed words.
self_contain__Prob007_data_accumulation_output: Input stalls only while output valid and downstream unready; concurrent output consumption and next-group input are accepted.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Output events occur on valid input counts 6, 11, and 16; bit ordering is continuous MSB-first packing.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Continuous MSB-first bitstream: two outputs from each three accepted bytes.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Second accepted byte completes a word; outputs update on that edge and hold otherwise.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: C_1 is the carry-in to bit zero; all 32 input combinations are combinationally checked.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Accept state reached on fourth bit; registered flag pulses on the next edge. Prefixes are retained for overlaps.
self_contain__Prob013_least_common_multiple: Subtractive Euclid with one finish edge after equality. For zero operands, GCD is the other operand and LCM is zero; busy inputs are ignored.
self_contain__Prob014_sequence_generator: Registered output trails rotating 001011 register by one edge.
self_contain__Prob015_vending_machine2: Coin inputs count as levels, with d1 priority. Dispense and change are combinational functions of accumulated balance and current selection, ending at the next rising edge; one change coin maximum.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Independent mod-seven counters on both edges; OR of their registered phases. Both reset to zero asynchronously.
self_contain__Prob017_arbitrary_fractional_frequency_division: In-period counter starts at zero; parity toggles at cycle counts 23 and 86 with reset parity selecting divide-by-eight.
self_contain__Prob020_write_state_machine_two_stage: Moore output asserted in S4; zero input holds S1 through S3.
self_contain__Prob023_gray_code_counter: Binary count advances on every second rising edge; Gray output changes with that advance.
self_contain__Prob024_multiplication_and_bitwise_operations: Unsigned 8-bit input multiplied by 251, full 16-bit product.
self_contain__Prob025_pulse_synchronization_circuit: Each sampled high fast pulse toggles a flag; two slow synchronizer stages and registered edge detection.
self_contain__Prob026_simple_stopwatch: Seconds run 1 through 60; reaching minute 60 freezes both counters.
self_contain__Prob027_settable_counter: number and zero are registered copies of the prior internal count; both reset to zero.
self_contain__Prob028_up_and_down_counter: Decimal modulo-ten up/down count; zero reflects the previous cycle’s number.
self_contain__Prob030_simple_implementation_RAM: Only addresses 0 through 7 are stimulated; same-address read/write returns old data. Memory starts at zero; later reset retention is not graded.
self_contain__Prob031_johnson_counter: Four-bit Johnson sequence rotates complemented LSB into MSB.
self_contain__Prob032_pipeline_multiplier: Two register stages; product sampled at one edge appears at output after the next edge.
self_contain__Prob033_traffic_lights: Startup is off for clock 9 and 8, then red starts at clock 10. During normal phases a pending state is chosen at count 3, enabled at count 2, and shown with reload at count 1; request clamps green to 10.
self_contain__Prob034_gaming_machine_billing_program: Charging overrides deduction; 10-bit balance wraps on overflow. Warning registers reflect balance before the edge and current boost mode.
