`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst;
  reg [5:0] stall;
  reg  flush;
  reg [31:0] new_pc;
  reg  branch_flag_i;
  reg [31:0] branch_target_address_i;
  wire [31:0] ref_pc, dut_pc;
  wire  ref_ce, dut_ce;
  RefModule ref_u (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(ref_pc), .ce(ref_ce));
  TopModule dut_u (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(dut_pc), .ce(dut_ce));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_pc !== dut_pc) || (ref_ce !== dut_ce)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial stall=0;
  initial flush=0;
  initial new_pc=0;
  initial branch_flag_i=0;
  initial branch_target_address_i=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst=1;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst=0;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      stall=$urandom;
      flush=$urandom;
      new_pc=$urandom;
      branch_flag_i=$urandom;
      branch_target_address_i=$urandom;
      if(i==350) rst=1; if(i==353) rst=0;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
