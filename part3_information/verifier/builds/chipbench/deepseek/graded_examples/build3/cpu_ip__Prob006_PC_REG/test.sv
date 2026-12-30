`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst, flush, branch_flag_i;
  reg [5:0] stall;
  reg [31:0] new_pc, branch_target_address_i;
  wire [31:0] ref_pc, dut_pc;
  wire ref_ce, dut_ce;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
              .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
              .pc(ref_pc), .ce(ref_ce));
  TopModule d(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
              .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
              .pc(dut_pc), .ce(dut_ce));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_pc !== dut_pc || ref_ce !== dut_ce) begin
          if (errors < 10) $display("MISMATCH at %0t: rst=%b stall=%b flush=%b bf=%b ref=%h/%b dut=%h/%b",
            $time, rst, stall, flush, branch_flag_i, ref_pc, ref_ce, dut_pc, dut_ce);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst = 1; flush = 0; stall = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
    repeat (3) @(posedge clk);
    check_en = 1;
    @(posedge clk); rst <= 0;
    for (i = 0; i < 500; i = i + 1) begin
      @(posedge clk);
      stall <= $urandom;
      flush <= ($urandom % 8 == 0);
      branch_flag_i <= $urandom;
      new_pc <= $urandom;
      branch_target_address_i <= $urandom;
    end
    @(posedge clk); rst <= 1;
    repeat (3) @(posedge clk);
    rst <= 0;
    for (i = 0; i < 20; i = i + 1) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
