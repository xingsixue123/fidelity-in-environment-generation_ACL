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
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({pc_ref,ce_ref} !== {pc_dut,ce_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
  TopModule dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));
  initial begin
    rst = 1'b1;
    stall = 6'd0;
    flush = 1'b0;
    new_pc = 32'd0;
    branch_flag_i = 1'b0;
    branch_target_address_i = 32'd0;
    rst=1; stall=0; flush=0; new_pc=0; branch_flag_i=0; branch_target_address_i=0;
    @(negedge clk);
    @(negedge clk);
    #1 check;
    rst=0;
    #1 check;
    repeat(400) begin
      @(negedge clk);
      rst = 0;
      stall = $urandom;
      flush = (($urandom & 7) == 0);
      new_pc = $urandom;
      branch_flag_i = $urandom;
      branch_target_address_i = $urandom;
      if (i % 37 == 0) begin stall[0]=1'b1; end
      #1 check;
    end
    @(negedge clk); rst=1; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst=0; #1 check;
    repeat(10) begin @(negedge clk); #1 check; end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
