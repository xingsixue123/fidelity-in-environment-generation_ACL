`timescale 1ns/1ps
module tb;
  reg [3:0] A_in;
  reg [3:0] B_in;
  reg  C_1;
  wire [3:0] ref_S, dut_S;
  wire  ref_CO, dut_CO;
  RefModule ref_u (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(ref_S), .CO(ref_CO));
  TopModule dut_u (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(dut_S), .CO(dut_CO));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_S !== dut_S) || (ref_CO !== dut_CO)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial A_in=0;
  initial B_in=0;
  initial C_1=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<16;i=i+1) begin A_in=i; #2; check; end
    for (i=0;i<16;i=i+1) begin B_in=i; #2; check; end
    for (i=0;i<500;i=i+1) begin
      A_in=$urandom;
      B_in=$urandom;
      C_1=$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
