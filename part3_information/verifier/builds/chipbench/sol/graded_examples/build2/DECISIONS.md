cpu_ip__Prob001_controller: Combinational decode of opcode, including unspecified opcodes through the decoder default; compare all controls after inputs settle, exact bits, no reset.
cpu_ip__Prob002_alu: Combinational 32-bit wraparound arithmetic and 5-bit shift amount; signedness applies only to specified operations; compare all 32 bits after settling, exact, no reset.
cpu_ip__Prob004_Branch_Unit: Combinational zero-extended 9-bit PC; JALR takes precedence over branch; compare all targets and PcSel after settling, exact, no reset.
cpu_ip__Prob005_ALU_Controller: Decode the full ALUOp/Funct3/Funct7 table, including noncanonical Funct7 values; compare Operation after settling, exact, no reset.
cpu_ip__Prob006_PC_REG: ce changes on positive edges under active-high reset; flush overrides stall, and stall suppresses branch; compare ce and pc after both clock phases, exact.
cpu_ip__Prob007_div: Active-high synchronous reset; start must remain high through completion, annul acts during calculation, ready appears after 34 edges or 2 for zero divisor; compare ready/result after clock settling, exact.
cpu_ip__Prob008_chapter12_ctrl: Combinational reset has priority over exceptions and exceptions over stalls; compare stall, flush, and new_pc after settling, exact.
cpu_ip__Prob009_cp0_reg: Active-high synchronous reset; compare registered CP0 state and read data after clock settling across writes, exceptions, interrupts, and read addresses, exact.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Active-low asynchronous reset; minimum is unsigned and appears through two registered stages; compare d after clock settling, exact.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Combinational difference and borrow for all eight input combinations; compare D/Co after settling, exact, no reset.
not_self_contain__Prob003_asynchronous_FIFO: Independent asynchronous active-low domain resets; full/empty use synchronized pointers and reads use registered RAM output; compare flags/data after both clock edges, exact known bits.
not_self_contain__Prob004_synchronous_FIFO: Active-low asynchronous reset for pointers and flags; concurrent read/write follow FIFO gating with registered RAM output; compare after clock settling, exact known bits.
not_self_contain__Prob005_8_bit_alu: Combinational 8-bit results with subtraction defined as A+~B modulo 256; compare after settling, exact, no reset.
not_self_contain__Prob006_cpu_top: Active-low asynchronous reset; fetch begins after release and the bus supplies ADD instructions when readM is asserted; compare readM, address, instruction count, port, and driven bus after clock settling, exact known bits.
self_contain__Prob000_Four-to-one_multiplexer: Combinational 2-bit data selection for every sel value; compare after settling, exact, no reset.
self_contain__Prob001_continuous_input_sequence_detect: Active-low asynchronous reset; pattern 01110001 is recognized from the previous 8-bit shift state, so match is registered one edge later; compare after clock settling, exact.
self_contain__Prob002_extraneous_items_sequence_detect: Active-low asynchronous reset; 011XXX110 uses registered front/back checks, producing two-cycle latency; compare after clock settling, exact.
self_contain__Prob003_non-overlapping_sequence_detect: Active-low asynchronous reset; each 6-bit group yields one Moore pulse at its sixth bit, including failed groups; compare after both clock phases, exact.
self_contain__Prob004_continuous_input_sequence_detect2: Active-low asynchronous reset; valid input gates sequence progress and output timing follows the registered detector; compare after clock settling, exact.
self_contain__Prob005_signal_generator: Active-low asynchronous reset; waveform choice changes preserve the current wave value and square timing starts a new phase; compare registered wave after both clock phases, exact.
self_contain__Prob006_data_serial-to-parallel_circuit: Active-low asynchronous reset; valid_a controls accepted bits and the output handshake is checked every cycle after clock settling, exact.
self_contain__Prob007_data_accumulation_output: Active-low asynchronous reset; accumulation occurs only on valid_a/ready_a transfers and valid_b obeys ready_b; compare ready, valid, and data after clock settling, exact.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Active-low asynchronous reset; valid_in gates 24-bit words and assembled 128-bit data is checked with valid_out after clock settling, exact known bits.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Active-low asynchronous reset; valid_in gates byte collection and 12-bit output framing is checked after clock settling, exact known bits.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Active-low asynchronous reset; valid bytes are packed in order into 16-bit words; compare valid_out and data_out after clock settling, exact known bits.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Combinational 4-bit sum and carry for all 512 operand/carry cases; compare after settling, exact, no reset.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Reset polarity follows the prompt's active-low rst; overlapping matches are permitted; compare flag after both clock phases, exact.
self_contain__Prob013_least_common_multiple: Active-low asynchronous reset; vld_in starts a multicycle GCD/LCM calculation and outputs are checked every clock including vld_out, exact known bits.
self_contain__Prob014_sequence_generator: Active-low asynchronous reset; free-running sequence is compared on every clock after settling, exact.
self_contain__Prob015_vending_machine2: Active-low reset; d1/d2 are levels counted each high cycle, d1 wins when both high, and change coincides with beverage output; compare after clock settling, exact.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Active-low reset; mod-7 positive/negative edge phases combine for 50% duty; compare divided clock after both phases, exact.
self_contain__Prob017_arbitrary_fractional_frequency_division: Active-low reset; 8/9-cycle periods use the stated c89 and M_N switching points; compare clk_out after both clock phases, exact.
self_contain__Prob020_write_state_machine_two_stage: Active-low asynchronous rst sets S0 and flag low; flag is a Moore output high only in S4; compare after both clock phases, exact.
self_contain__Prob023_gray_code_counter: Active-low asynchronous reset; Gray output advances every second rising edge and wraps after 16 values; compare stable post-edge output, exact.
self_contain__Prob024_multiplication_and_bitwise_operations: Combinational unsigned multiplication by 0xFB, retaining the low 16 bits; compare all 256 inputs after settling, exact, no reset.
self_contain__Prob025_pulse_synchronization_circuit: Active-low asynchronous reset in both domains; each high fast-clock sample toggles the flag and creates one slow-cycle pulse after two slow edges; compare after both clocks' phases, exact.
self_contain__Prob026_simple_stopwatch: Active-low asynchronous reset; seconds roll 60 to 1 and minutes stop at 60; compare both counters after clock settling, exact.
self_contain__Prob027_settable_counter: Active-low asynchronous reset clears number and zero; internal count precedes registered number by one edge, with zero derived from the delayed value; compare after clock settling, exact.
self_contain__Prob028_up_and_down_counter: Active-low asynchronous reset; decimal count wraps at 0/9 and zero flags the previous number on the following edge; compare after clock settling, exact.
self_contain__Prob030_simple_implementation_RAM: Active-low asynchronous reset clears read_data; 8-word memory starts zero, read is registered and holds when disabled, and simultaneous read sees old data; compare after clock settling, exact.
self_contain__Prob031_johnson_counter: Active-low asynchronous reset; Q follows the specified eight-state Johnson cycle on positive edges; compare after clock settling, exact.
self_contain__Prob032_pipeline_multiplier: Active-low asynchronous reset; unsigned 4x4 product has exactly two registered stages and accepts inputs each edge; compare after clock settling, exact.
self_contain__Prob033_traffic_lights: Active-low asynchronous reset; countdown and lights use the specified two-stage lag, with requests shortening green to 10; compare lights and timer after clock settling, exact.
self_contain__Prob034_gaming_machine_billing_program: Active-low asynchronous reset; set has priority over deduction and warnings register the previous balance; compare remain and warning lights after clock settling, exact.
