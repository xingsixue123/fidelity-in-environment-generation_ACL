`timescale 1ns/1ps
module tb;
  reg [7:0] A;
  wire [15:0] ref_B, dut_B;
  RefModule ref_u (.A(A), .B(ref_B));
  TopModule dut_u (.A(A), .B(dut_B));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_B !== dut_B)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial A=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<500;i=i+1) begin
      A=$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
