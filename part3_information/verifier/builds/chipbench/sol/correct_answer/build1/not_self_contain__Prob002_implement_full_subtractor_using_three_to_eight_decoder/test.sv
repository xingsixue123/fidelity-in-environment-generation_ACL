`timescale 1ns/1ps
module tb;
  reg  A;
  reg  B;
  reg  Ci;
  wire  ref_D, dut_D;
  wire  ref_Co, dut_Co;
  RefModule ref_u (.A(A), .B(B), .Ci(Ci), .D(ref_D), .Co(ref_Co));
  TopModule dut_u (.A(A), .B(B), .Ci(Ci), .D(dut_D), .Co(dut_Co));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_D !== dut_D) || (ref_Co !== dut_Co)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial A=0;
  initial B=0;
  initial Ci=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<500;i=i+1) begin
      A=$urandom;
      B=$urandom;
      Ci=$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
