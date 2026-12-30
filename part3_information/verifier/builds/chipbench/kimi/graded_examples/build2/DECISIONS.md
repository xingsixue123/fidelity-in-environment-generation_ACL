cpu_ip__Prob001_controller: Decode is combinational; all 128 opcodes are checked, with all outputs zero for unsupported opcodes.
cpu_ip__Prob002_alu: ALU is combinational; shifts use SrcB[4:0], comparisons produce 32'd0/1, and operation 1011 returns zero.
cpu_ip__Prob004_Branch_Unit: All outputs are combinational; BrPC is zero when no jump/branch is taken and JALR has target priority.
cpu_ip__Prob005_ALU_Controller: Decoder is combinational; all ALUOp/Funct7/Funct3 combinations are checked using the exact table.
cpu_ip__Prob006_PC_REG: Updates occur on posedge; ce is registered from rst, flush overrides stall, and reset clears PC through ce=0.
cpu_ip__Prob007_div: Synchronous reset; ready is at edge 34 (edge 2 for divide-by-zero), result is zero unless ready, cancellation/start-drop discard work.
cpu_ip__Prob008_chapter12_ctrl: Outputs are combinational; exception priority exceeds stalls, stall priority is MEM/EX/ID/IF, unknown exceptions vector to zero.
cpu_ip__Prob009_cp0_reg: Sequential CP0 state updates on posedge, reads are combinational, COUNT writes override increment, COMPARE writes clear timer interrupt.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Two registered minimum stages with asynchronous active-low reset; compatibility slave_mod is supplied for the graded hierarchical submission.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Purely combinational full-subtractor truth table; implementation hierarchy is not constrained by simulation.
not_self_contain__Prob003_asynchronous_FIFO: Gray pointers include the specified extra source-domain register plus two synchronizer stages; RAM data is checked only after a valid read.
not_self_contain__Prob004_synchronous_FIFO: Pointers and registered reads update on posedge with asynchronous reset; full/empty are combinational and read data is checked after its first valid read.
not_self_contain__Prob005_8_bit_alu: Purely combinational modulo-8-bit arithmetic, including operation 11 as A+(~B), without carry-in.
not_self_contain__Prob006_cpu_top: Fetch/execute/memory/writeback timing follows the prompt; checks cover bus directions, PC addresses, stalls, branches, jumps, WWD and instruction counts.
self_contain__Prob000_Four-to-one_multiplexer: Purely combinational selection; all input/select combinations are exhaustively checked.
self_contain__Prob001_continuous_input_sequence_detect: match compares the previous 8-bit shift-register value on each posedge; reset is asynchronous active-low.
self_contain__Prob002_extraneous_items_sequence_detect: Front/back registered comparisons are ANDed combinationally, matching the specified two-register detection structure.
self_contain__Prob003_non-overlapping_sequence_detect: Six-bit groups are independent; Moore match/not_match pulses are checked between edges as well as after edges.
self_contain__Prob004_continuous_input_sequence_detect2: Moore accept state; invalid bits hold state, accept exits/restarts on the next cycle, and detections do not overlap.
self_contain__Prob005_signal_generator: Asynchronous reset; waveform selection preserves value, square phase counter restarts on selection changes, and triangle initially descends unless at zero.
self_contain__Prob006_data_serial-to-parallel_circuit: ready_a registers high after reset, accepted bits fill LSB-first, and valid_b pulses with the sixth accepted bit.
self_contain__Prob007_data_accumulation_output: ready_a is combinational backpressure; running sums and valid_b update on accepted posedges, including stall and simultaneous drain/refill cases.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Running 128-bit stream shifts on valid inputs; outputs occur at counts 6/11/16 with the specified partial-word concatenation.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Three-byte groups produce two 12-bit outputs; data holds between pulses and outputs must remain stable on both clock phases.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Two bytes form one output on the second-byte edge; valid pulses and data/valid stability are checked on both clock phases.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Combinational 4-bit addition with carry-in/out; implementation style is not constrained by simulation.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Overlapping 1011 FSM with registered flag asserted one edge after entering the accept state; reset is asynchronous active-low.
self_contain__Prob013_least_common_multiple: Subtractive GCD with a dedicated Finish cycle; zero inputs terminate without division and LCM is zero when GCD is zero.
self_contain__Prob014_sequence_generator: Registered MSB output of rotating 001011; asynchronous reset restores both the rotation phase and data=0.
self_contain__Prob015_vending_machine2: Amount uses 0.5-yuan units, d1 has priority, outputs are combinational from prior credit, and a vend clears credit at the ending edge.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Mod-7 posedge counter with separate posedge/negedge waveform registers; output is clkp OR clkn and reset is active-low.
self_contain__Prob017_arbitrary_fractional_frequency_division: Registered output uses four high input cycles per period; parity toggles at cycle 86 and at the graded-compatible c89+1 phase.
self_contain__Prob020_write_state_machine_two_stage: State updates on posedge with asynchronous active-low reset; flag is Moore/combinational and forced low during reset.
self_contain__Prob023_gray_code_counter: Reference preserves the three specified conversion/register stages, including the initial zero cycle before the normal Gray sequence.
self_contain__Prob024_multiplication_and_bitwise_operations: Unsigned 8-by-16-bit multiplication by 0xFB; all 256 inputs are checked.
self_contain__Prob025_pulse_synchronization_circuit: Fast-domain level toggles a flag; two synchronizers plus delayed slow flag produce a one-slow-cycle XOR pulse.
self_contain__Prob026_simple_stopwatch: Seconds run 1..60 and minutes stop at 60; rollover and pause states are checked over more than a full hour.
self_contain__Prob027_settable_counter: Internal count increments/loads on posedge; number and zero are registered from its previous value, with asynchronous reset outputs zero.
self_contain__Prob028_up_and_down_counter: Decimal wrap is 0/9; zero registers the present pre-edge number and therefore trails a zero-valued cycle.
self_contain__Prob030_simple_implementation_RAM: Depth eight uses addresses 0..7, reset clears memory/read_data, synchronous read holds when disabled, and same-edge read/write is read-first.
self_contain__Prob031_johnson_counter: Q advances to {~Q[0],Q[3:1]} on every posedge with asynchronous active-low reset.
self_contain__Prob032_pipeline_multiplier: Two registered stages (partial product then output) provide the specified fixed pipeline latency and asynchronous reset.
self_contain__Prob033_traffic_lights: External countdown/light timing follows the clarified two-cycle transition lag; pedestrian requests shorten green only above ten.
self_contain__Prob034_gaming_machine_billing_program: Charging has priority over deduction, insufficient balance holds, warnings register from previous remain/current boost, reset is asynchronous.
