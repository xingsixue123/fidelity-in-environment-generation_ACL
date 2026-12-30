`timescale 1ns/1ps
module tb;
  reg  clk_fast;
  reg  clk_slow;
  reg  rst_n;
  reg  data_in;
  wire  ref_data_out, dut_data_out;
  RefModule ref_u (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(ref_data_out));
  TopModule dut_u (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(dut_data_out));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_data_out !== dut_data_out)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk_fast=0; forever #2 clk_fast=~clk_fast; end
  initial begin clk_slow=0; forever #20 clk_slow=~clk_slow; end
  initial data_in=0;
  always @(posedge clk_fast) begin #1; if (testing) check; end
  always @(posedge clk_slow) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst_n=0;
    #2;
    repeat (2) @(posedge clk_fast); #1; testing=1;
    repeat (3) @(negedge clk_fast);
    rst_n=1;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk_fast);
      data_in=(i%80==0);
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk_fast);
    completed=1;
    $finish;
  end
endmodule
