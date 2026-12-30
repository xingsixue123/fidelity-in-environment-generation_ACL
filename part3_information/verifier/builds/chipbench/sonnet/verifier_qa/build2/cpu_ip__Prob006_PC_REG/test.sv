`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg rst;
  reg [5:0] stall;
  reg flush;
  reg [31:0] new_pc;
  reg branch_flag_i;
  reg [31:0] branch_target_address_i;
  wire [31:0] pc_r;
  wire [31:0] pc_d;
  wire ce_r;
  wire ce_d;

  RefModule ref_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_r), .ce(ce_r));
  TopModule dut_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_d), .ce(ce_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [32:0] vr_raw = {pc_r, ce_r};
  wire [32:0] vd = {pc_d, ce_d};
  wire [32:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({223'b0, vr}, {223'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    rst <= 1; stall <= 0; flush <= 0; new_pc <= 32'h1000; branch_flag_i <= 0; branch_target_address_i <= 32'h2000;
    @(posedge clk); #2;

    // start-up reset: rst held for 4 clock edges (rst applied from t=0), released 2 ns after the 4th edge
    @(posedge clk); #2; @(posedge clk); #2; @(posedge clk); #2;
    rst = 0;                      // edge 5 is the first edge with rst low: ce still 0 -> pc must be 0
    @(posedge clk); #2;                          // after edge 5: pc == 0, ce == 1
    @(posedge clk); #2;                          // after edge 6: pc == 4
    @(posedge clk); #2; @(posedge clk); #2;                     // 8, 12
    // random traffic with coinciding flush / stall / branch
    for (n = 0; n < 12000; n = n + 1) begin
      case ((n / 1500) % 4)
        0: begin stall = $urandom; if ($urandom % 2) stall[0] = 1'b0; flush = ($urandom % 8 == 0); branch_flag_i = ($urandom % 4 == 0); end
        1: begin stall = {$urandom} & 6'h3f; stall[0] = ($urandom % 3 == 0); flush = ($urandom % 3 == 0); branch_flag_i = $urandom; end
        2: begin stall = 6'b0; stall[0] = ($urandom % 2); flush = ($urandom % 16 == 0); branch_flag_i = ($urandom % 2); end
        default: begin stall = 6'b0; flush = 1'b0; branch_flag_i = ($urandom % 10 == 0); stall[0] = ($urandom % 10 == 0); end
      endcase
      new_pc = $urandom; branch_target_address_i = $urandom;
      if (n % 97 == 0) new_pc = 32'hfffffffc;                // wrap-around of pc+4 after flush
      if (n % 89 == 0) branch_target_address_i = 32'hfffffffc;
      @(posedge clk); #2;
    end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
