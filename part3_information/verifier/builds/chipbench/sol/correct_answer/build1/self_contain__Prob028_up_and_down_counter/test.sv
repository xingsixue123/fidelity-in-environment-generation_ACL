`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst_n;
  reg  mode;
  wire [3:0] ref_number, dut_number;
  wire  ref_zero, dut_zero;
  RefModule ref_u (.clk(clk), .rst_n(rst_n), .mode(mode), .number(ref_number), .zero(ref_zero));
  TopModule dut_u (.clk(clk), .rst_n(rst_n), .mode(mode), .number(dut_number), .zero(dut_zero));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_number !== dut_number) || (ref_zero !== dut_zero)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial mode=0;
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
      mode=$urandom;
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
