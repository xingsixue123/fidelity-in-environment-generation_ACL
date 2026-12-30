self_contain__Prob000_Four-to-one_multiplexer: Arbitrary 2-bit data values; combinational selection.
self_contain__Prob001_continuous_input_sequence_detect: Registered match uses pre-edge shift contents; async reset.
self_contain__Prob002_extraneous_items_sequence_detect: Two registered check stages after shift; async reset.
self_contain__Prob003_non-overlapping_sequence_detect: Six fixed-bit groups; registered result at bit six; async reset.
self_contain__Prob004_continuous_input_sequence_detect2: Moore accept state; valid zero in accept state starts next match; invalid in accept resets.
self_contain__Prob005_signal_generator: Square toggles at edge ten; selection retains waveform state; triangle initially descends.
self_contain__Prob006_data_serial-to-parallel_circuit: Ready rises first edge after reset; six accepted bits make registered output.
self_contain__Prob007_data_accumulation_output: Running sum is registered on each accepted input; fourth input raises valid; ready drops only under backpressure.
self_contain__Prob008_non-integer_data_width_conversion_24to128: Continuous bit stream, outputs on valid inputs six, eleven and sixteen; word holds otherwise.
self_contain__Prob009_non-integer_data_width_conversion_8to12: Two outputs per three valid bytes; registered output holds between words.
self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16: Output updates at edge receiving second byte; one cycle registered output.
self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit: Functional sum and carry checked; gate structure ungraded.
self_contain__Prob012_state_machine_overlapping_sequence_detection: Overlapping 1011 detection with one extra registered cycle after accept.
self_contain__Prob013_least_common_multiple: One subtraction per edge, equality detection edge, then Finish pulse; outputs checked only when valid.
self_contain__Prob014_sequence_generator: Registered MSB of rotating 001011; async reset phase.
self_contain__Prob015_vending_machine2: Amount in half yuan; level coins, d1 priority; outputs reflect pre-edge amount and selected price.
self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half: Mod-seven counter; OR of posedge and negedge phase registers, exact phase.
self_contain__Prob017_arbitrary_fractional_frequency_division: Counter cycles between divisor 8 and 9 at counts 23 and 86; output high for first four counts.
self_contain__Prob020_write_state_machine_two_stage: Five-state Moore machine with reset-gated output.
self_contain__Prob023_gray_code_counter: Advance Gray output every second edge; second release edge gives 0001.
self_contain__Prob024_multiplication_and_bitwise_operations: Unsigned 8 by 0xfb multiplication, full 16-bit product.
self_contain__Prob025_pulse_synchronization_circuit: Fast level toggles flag; slow two-flop synchronizer plus edge detector.
self_contain__Prob026_simple_stopwatch: Second starts at 1; minute advances after 60 and freezes at 60 with second 1.
self_contain__Prob027_settable_counter: number and zero follow prior internal count; zero held low during reset.
self_contain__Prob028_up_and_down_counter: Decimal wrap and registered zero from pre-edge number.
self_contain__Prob030_simple_implementation_RAM: RAM starts zero; registered old-data read; reset clears read output only.
self_contain__Prob031_johnson_counter: Four-bit Johnson rotation; async reset.
self_contain__Prob032_pipeline_multiplier: One input stage then output stage; inputs held zero during reset.
self_contain__Prob033_traffic_lights: State transition at countdown 3; light enables and visible lights each add one edge; reload at visible change for 10/60/5 clock periods.
self_contain__Prob034_gaming_machine_billing_program: Charging takes priority; wrap modulo 1024; warnings use pre-edge balance and current boost.
cpu_ip__Prob001_controller: Nine listed RISC-V opcode classes; every output zero for unlisted opcodes.
cpu_ip__Prob002_alu: Pure combinational operations; opcode 11 excluded from stimulus.
cpu_ip__Prob004_Branch_Unit: JALR priority over taken branch; PC zero extended.
cpu_ip__Prob005_ALU_Controller: Exact ALUOp/Funct decode table.
cpu_ip__Prob006_PC_REG: Registered ce; pc uses previous ce, flush then stall then branch priority; reset exit delayed.
cpu_ip__Prob007_div: Start-edge magnitudes; result-edge signs; 34-edge ordinary and 2-edge zero latency; held result until start falls.
cpu_ip__Prob008_chapter12_ctrl: Exception overrides stalls; new_pc ungraded for stall-only cases.
cpu_ip__Prob009_cp0_reg: Synchronous register reset, combinational reads; exception fields override writes; IP sampled each clock.
not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers: Two registered stages from inputs to d; unsigned minimum.
not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder: Full subtractor truth table; decoder structure ungraded.
not_self_contain__Prob003_asynchronous_FIFO: WIDTH=8 DEPTH=16; binary pointer moves then Gray register then two-domain synchronizer; exact flags and held RAM read.
not_self_contain__Prob004_synchronous_FIFO: Default depth 16 and overrides 4,32; flags immediately follow pointers; simultaneous full/empty operations gated independently.
not_self_contain__Prob005_8_bit_alu: Fourth operation is A-B-1 modulo 256.
not_self_contain__Prob006_cpu_top: Shared instruction memory; fetch/execute lockstep; program covers ADI,LHI,ORI,ADD,SUB,ORR,WWD,BEQ,JMP only.
