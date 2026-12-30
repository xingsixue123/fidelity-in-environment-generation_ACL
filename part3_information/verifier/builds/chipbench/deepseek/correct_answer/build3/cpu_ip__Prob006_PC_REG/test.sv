`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst;
  reg [5:0] stall;
  reg flush;
  reg [31:0] new_pc;
  reg branch_flag_i;
  reg [31:0] branch_target_address_i;
  wire [31:0] pc_ref;
  wire [31:0] pc_dut;
  wire ce_ref;
  wire ce_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [32:0] ref_vec = {pc_ref, ce_ref};
  wire [32:0] dut_vec = {pc_dut, ce_dut};

  RefModule r (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
  TopModule d (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    clk = 0;
    rst = 0;
    stall = 0;
    flush = 0;
    new_pc = 0;
    branch_flag_i = 0;
    branch_target_address_i = 0;
    rst = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst = 0;
    checking = 1;
    @(posedge clk);
    for (i = 0; i < 800; i = i + 1) begin
      if (i > 0 && (i % 200) == 0) begin
        @(negedge clk); rst = 1;
        @(posedge clk);
        @(posedge clk);
        @(negedge clk); rst = 0;
      end
      @(posedge clk);
      stall <= $urandom;
      flush <= $urandom;
      new_pc <= $urandom;
      branch_flag_i <= $urandom;
      branch_target_address_i <= $urandom;
    end
    @(posedge clk); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
