`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst_n;
  reg [9:0] money;
  reg  set;
  reg  boost;
  wire [9:0] ref_remain, dut_remain;
  wire  ref_yellow, dut_yellow;
  wire  ref_red, dut_red;
  RefModule ref_u (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(ref_remain), .yellow(ref_yellow), .red(ref_red));
  TopModule dut_u (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(dut_remain), .yellow(dut_yellow), .red(dut_red));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_remain !== dut_remain) || (ref_yellow !== dut_yellow) || (ref_red !== dut_red)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial money=0;
  initial set=0;
  initial boost=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst_n=0;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst_n=1;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      money=$urandom;
      set=(i%13==0);
      boost=$urandom;
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
