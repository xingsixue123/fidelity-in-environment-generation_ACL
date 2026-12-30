`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst_n;
  reg  pass_request;
  wire [7:0] ref_clock, dut_clock;
  wire  ref_red, dut_red;
  wire  ref_yellow, dut_yellow;
  wire  ref_green, dut_green;
  RefModule ref_u (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(ref_clock), .red(ref_red), .yellow(ref_yellow), .green(ref_green));
  TopModule dut_u (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(dut_clock), .red(dut_red), .yellow(dut_yellow), .green(dut_green));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_clock !== dut_clock) || (ref_red !== dut_red) || (ref_yellow !== dut_yellow) || (ref_green !== dut_green)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial pass_request=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst_n=0;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst_n=1;
    for (i=0;i<4000;i=i+1) begin
      @(negedge clk);
      pass_request=($urandom%4!=0);
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
