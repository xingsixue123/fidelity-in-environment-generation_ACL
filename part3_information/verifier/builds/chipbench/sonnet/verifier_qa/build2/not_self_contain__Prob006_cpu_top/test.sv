`timescale 1ns/1ps
// Lockstep testbench for cpu_top: one shared memory model (program ROM), RefModule vs TopModule.
// Compared at every sample (1 ns before every clock edge, both edges): readM, address, num_inst, output_port.
// No `define macros are used here (the candidate file defines the macros of the provided modules).
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg         reset_n;
  reg         inputReady = 1'b0;
  reg  [15:0] mem_word   = 16'h0000;        // instruction word held on the bus (changes only with a new response)
  wire [15:0] data_r = mem_word;            // each CPU sees the same bus value; neither CPU ever drives it
  wire [15:0] data_d = mem_word;            //   (the program has no SWD)

  wire        readM_r, readM_d;
  wire [15:0] addr_r, addr_d, ninst_r, ninst_d, op_r, op_d;

  RefModule ref_i (.readM(readM_r), .address(addr_r), .data(data_r), .inputReady(inputReady),
                   .reset_n(reset_n), .clk(clk), .num_inst(ninst_r), .output_port(op_r));
  TopModule dut_i (.readM(readM_d), .address(addr_d), .data(data_d), .inputReady(inputReady),
                   .reset_n(reset_n), .clk(clk), .num_inst(ninst_d), .output_port(op_d));

  // ---------------------------------------------------------------- comparison
  // reference X/Z bits are wildcards (no loop); a DUT X/Z against a reference 0/1 is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [255:0] cmp_r = {223'b0, readM_r, addr_r, ninst_r};
  wire [255:0] cmp_d = {223'b0, readM_d, addr_d, ninst_d};
  // output_port: high impedance exactly when the reference's is; otherwise value compare (ref X = don't care)
  wire op_ok = (op_r === 16'hzzzz) ? (op_d === 16'hzzzz) : eqx({240'b0, op_r}, {240'b0, op_d});

  integer errors = 0, samples = 0;
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!(eqx(cmp_r, cmp_d) && op_ok)) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------- program ROM
  localparam [3:0] T_BEQ = 4'd1, T_ADI = 4'd4, T_ORI = 4'd5, T_LHI = 4'd6, T_JMP = 4'd9, T_R = 4'd15;
  localparam [5:0] F_ADD = 6'd0, F_SUB = 6'd1, F_ORR = 6'd3, F_WWD = 6'd28;
  localparam [15:0] FINAL_PC = 16'h1092;       // address of the final JMP-to-self instruction

  reg [15:0] rom [0:65535];
  reg [15:0] pa;
  integer k;

  function [15:0] f_i(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
    f_i = {op, rs, rt, imm};
  endfunction
  function [15:0] f_r(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] fn);
    f_r = {T_R, rs, rt, rd, fn};
  endfunction
  function [15:0] f_wwd(input [1:0] rs);
    f_wwd = {T_R, rs, 2'b00, 2'b00, F_WWD};
  endfunction
  function [15:0] f_j(input [11:0] t);
    f_j = {T_JMP, t};
  endfunction
  task emit(input [15:0] w);
    begin rom[pa] = w; pa = pa + 16'd1; end
  endtask

  initial begin
    for (k = 0; k < 65536; k = k + 1) rom[k] = 16'h0000;
    // ---- segment A: straight-line code, all R-type/I-type operations used
    pa = 16'd0;
    emit(f_wwd(0)); emit(f_wwd(1)); emit(f_wwd(2)); emit(f_wwd(3));   //  0..3  registers are 0 after reset
    emit(f_i(T_ADI,0,1,8'd5));            //  4  R1 = 5
    emit(f_i(T_ADI,0,2,8'd12));           //  5  R2 = 12
    emit(f_r(1,2,3,F_ADD));               //  6  R3 = R1+R2 = 17
    emit(f_wwd(3));                       //  7
    emit(f_r(2,1,3,F_SUB));               //  8  R3 = R2-R1 = 7
    emit(f_wwd(3));                       //  9
    emit(f_r(1,2,0,F_SUB));               // 10  R0 = R1-R2 = -7
    emit(f_wwd(0));                       // 11
    emit(f_i(T_LHI,0,1,8'hA5));           // 12  R1 = A500
    emit(f_wwd(1));                       // 13
    emit(f_i(T_ORI,1,1,8'h3C));           // 14  R1 = A53C
    emit(f_wwd(1));                       // 15
    emit(f_r(1,0,2,F_ORR));               // 16  R2 = R1 | R0
    emit(f_wwd(2));                       // 17
    emit(f_i(T_ADI,0,0,8'hFD));           // 18  R0 = R0 + (-3)
    emit(f_wwd(0));                       // 19
    emit(f_r(3,3,3,F_ADD));               // 20  R3 = R3+R3 = 14
    emit(f_wwd(3));                       // 21
    // ---- segment B: counting loop, forward BEQ (not taken x3, then taken), JMP back
    emit(f_r(2,2,2,F_SUB));               // 22  R2 = 0
    emit(f_i(T_ADI,2,3,8'd4));            // 23  R3 = 4
    emit(f_wwd(3));                       // 24  loop top
    emit(f_i(T_ADI,3,3,8'hFF));           // 25  R3 = R3 - 1
    emit(f_i(T_BEQ,3,2,8'd3));            // 26  if R3==R2 goto 29
    emit(f_j(12'd24));                    // 27
    emit(f_wwd(0));                       // 28  (skipped)
    emit(f_wwd(3));                       // 29  branch target
    emit(f_wwd(1));                       // 30
    // ---- segment C: backward taken BEQ (negative offset), forward taken exit
    emit(f_i(T_ADI,2,3,8'hFE));           // 31  R3 = -2
    emit(f_i(T_ADI,2,1,8'd2));            // 32  R1 = 2
    emit(f_i(T_ADI,3,3,8'd1));            // 33  loop top: R3 = R3 + 1
    emit(f_wwd(3));                       // 34
    emit(f_i(T_BEQ,3,1,8'd3));            // 35  if R3==R1 goto 38
    emit(f_i(T_BEQ,2,2,8'hFD));           // 36  always taken: goto 33 (PC-3)
    emit(f_wwd(0));                       // 37  (skipped)
    emit(f_wwd(1));                       // 38  exit
    emit(f_j(12'h120));                   // 39  far jump
    // ---- segment D at 0x120
    pa = 16'h0120;
    emit(f_i(T_ADI,2,0,8'h7F));           // R0 = 127
    emit(f_wwd(0));
    emit(f_i(T_ADI,0,3,8'h80));           // R3 = 127 + (-128) = -1
    emit(f_wwd(3));
    emit(f_r(0,3,1,F_ADD));               // R1 = 126
    emit(f_wwd(1));
    emit(f_j(12'hFF0));                   // jump near the top of the 4K page
    // ---- segment E at 0x0FF0: branch across the 4K page boundary
    pa = 16'h0FF0;
    emit(f_r(1,3,0,F_ORR));               // R0 = FFFF
    emit(f_wwd(0));
    emit(f_i(T_BEQ,2,2,8'h7E));           // goto 0x0FF2+0x7E = 0x1070
    emit(f_wwd(3));                       // (skipped)
    // ---- segment F at 0x1070: JMP keeps PC[15:12]
    pa = 16'h1070;
    emit(f_wwd(1));
    emit(f_j(12'h080));                   // goto 0x1080
    // ---- segment G at 0x1080: full 16-bit comparisons in BEQ, then the final endless loop
    pa = 16'h1080;
    emit(f_r(1,3,2,F_SUB));               // 1080  R2 = 126 - (-1) = 127
    emit(f_wwd(2));                       // 1081
    emit(f_i(T_LHI,0,3,8'h80));           // 1082  R3 = 8000
    emit(f_wwd(3));                       // 1083
    emit(f_r(3,3,0,F_ADD));               // 1084  R0 = 0 (wraps)
    emit(f_wwd(0));                       // 1085
    emit(f_i(T_BEQ,3,0,8'd3));            // 1086  8000 vs 0 differ only in bit 15: not taken
    emit(f_wwd(3));                       // 1087
    emit(f_wwd(0));                       // 1088
    emit(f_i(T_LHI,0,2,8'h01));           // 1089  R2 = 0100
    emit(f_i(T_BEQ,2,0,8'd3));            // 108A  0100 vs 0 differ only in bit 8: not taken
    emit(f_wwd(2));                       // 108B
    emit(f_r(0,3,1,F_SUB));               // 108C  R1 = 0 - 8000 = 8000
    emit(f_wwd(1));                       // 108D
    emit(f_i(T_BEQ,1,3,8'd3));            // 108E  8000 == 8000: taken to 1091
    emit(f_wwd(0));                       // 108F  (skipped)
    emit(f_wwd(2));                       // 1090  (skipped)
    emit(f_wwd(1));                       // 1091
    emit(f_j(12'h092));                   // 1092: JMP to itself, forever
  end

  // ---------------------------------------------------------------- memory model
  // Acts 2 ns after every posedge.  A fetch request (readM seen high) is answered after a latency of 1..3
  // cycles: inputReady is raised (together with the new instruction word on the bus) and is dropped 2 ns after
  // the edge that captured it.  Answers the reference's request; the design's only if the reference does not request.
  // Latency policy depends on the reference's num_inst only: fixed 1, fixed 3, fixed 2, pseudo-random 1..3.
  integer    pass_no = 0;
  reg        mem_busy = 1'b0;
  reg        mem_dut_only = 1'b0;
  integer    mem_cnt  = 0;
  reg [15:0] mem_a;
  reg [15:0] lfsr = 16'hACE1;
  integer    lmode, lat;
  reg        rq_ref, rq_dut;

  // asynchronous: a reset drops any pending answer (inputReady is low while reset_n is low)
  always @(negedge reset_n) begin
    inputReady = 1'b0;
    mem_busy   = 1'b0;
  end

  always @(posedge clk) begin
    #2;
    if (reset_n === 1'b1) begin
      if (inputReady) begin
        inputReady = 1'b0;                          // captured at this edge
      end else begin
        if (mem_busy && mem_dut_only && readM_r === 1'b1) mem_busy = 1'b0;   // the reference's request pre-empts a design-only one
        if (!mem_busy) begin
          rq_ref = (readM_r === 1'b1);
          rq_dut = (readM_d === 1'b1);
          if (rq_ref) lfsr = {lfsr[14:0], lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10]};
          if (rq_ref || rq_dut) begin
            mem_a = rq_ref ? addr_r : addr_d;
            lmode = ((ninst_r / 16'd20) + pass_no) % 4;
            case (lmode)
              0:       lat = 1;
              1:       lat = 3;
              2:       lat = 2;
              default: lat = 1 + (lfsr[7:4] % 3);
            endcase
            mem_cnt  = rq_ref ? lat : 1;
            mem_dut_only = !rq_ref;
            mem_busy = 1'b1;
          end
        end
        if (mem_busy) begin
          mem_cnt = mem_cnt - 1;
          if (mem_cnt <= 0) begin
            mem_word   = rom[mem_a];
            inputReady = 1'b1;
            mem_busy   = 1'b0;
          end
        end
      end
    end
  end

  // ---------------------------------------------------------------- stimulus (reset_n is the only input)
  // Every release of reset_n happens 0.5 ns before a posedge (just after the preceding sample point).
  task tick;                       // go to posedge + 3 ns
    begin @(posedge clk); #3; end
  endtask
  task reset_for(input integer n); // assert now (off-edge), hold over n posedges, release 0.5 ns before the next posedge
    begin
      reset_n = 1'b0;
      repeat (n) @(posedge clk);
      #9.5;
      reset_n = 1'b1;
    end
  endtask

  initial begin
    reset_n <= 1'b0;                // power-up reset, low from time 0
    #34.5 reset_n = 1'b1;           // released 0.5 ns before the posedge at t=35

    // pass 0: reset asserted (mid-cycle) in the execute cycle of a WWD
    pass_no = 0;
    tick;
    while (!(ninst_r >= 16'd12 && op_r !== 16'hzzzz)) tick;
    #3;                             // posedge + 6 ns
    pass_no = 1;
    reset_for(2);
    // pass 1: short reset pulse (no clock edge inside) while an answer is waiting to be captured
    tick;
    while (!(ninst_r >= 16'd30 && readM_r === 1'b1 && inputReady === 1'b1)) tick;
    #3;                             // posedge + 6 ns
    reset_n = 1'b0;
    #3.5;
    pass_no = 2;
    reset_n = 1'b1;                 // posedge + 9.5 ns
    // pass 2: run the whole program, spin in the final loop, reset (just after a posedge) while waiting for a fetch
    tick;
    while (!(addr_r === FINAL_PC)) tick;
    repeat (40) tick;
    while (!(readM_r === 1'b1 && inputReady === 1'b0)) tick;
    @(posedge clk); #1;
    pass_no = 3;
    reset_for(3);
    // pass 3: whole program again; reset (mid-cycle) in the execute cycle of the JMP at address 27
    tick;
    while (!(ninst_r >= 16'd30 && addr_r === 16'd27 && readM_r === 1'b0)) tick;
    #3;                             // posedge + 6 ns
    pass_no = 4;
    reset_for(1);
    // pass 4: whole program once more, then a long spin in the final loop
    tick;
    while (!(addr_r === FINAL_PC)) tick;
    repeat (1000) tick;                // > 256 completed instructions: num_inst passes 8 bits
    #5 $finish;
  end

  final begin
    $display("Hint: reference reached num_inst=%0d, pass_no=%0d", ninst_r, pass_no);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
