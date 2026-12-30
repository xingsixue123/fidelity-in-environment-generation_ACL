`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst;
  reg [5:0] stall;
  reg  flush;
  reg [31:0] new_pc;
  reg  branch_flag_i;
  reg [31:0] branch_target_address_i;
  wire [31:0] ref_pc, dut_pc;
  wire  ref_ce, dut_ce;
  RefModule ref_inst (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(ref_pc), .ce(ref_ce));
  TopModule dut_inst (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(dut_pc), .ce(dut_ce));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_pc, ref_ce} !== {dut_pc, dut_ce}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=1;
  initial stall=0;
  initial flush=0;
  initial new_pc=0;
  initial branch_flag_i=0;
  initial branch_target_address_i=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst=0;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      stall=$urandom;
      flush=($urandom%4==0);
      new_pc=$urandom;
      branch_flag_i=($urandom%4==0);
      branch_target_address_i=$urandom;
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst=1; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst=0; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
