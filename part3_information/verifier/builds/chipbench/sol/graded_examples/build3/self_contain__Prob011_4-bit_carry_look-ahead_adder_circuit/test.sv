`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [3:0] A_in;
  reg [3:0] B_in;
  reg  C_1;
  wire [3:0] ref_S, dut_S;
  wire  ref_CO, dut_CO;
  RefModule ref_inst (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(ref_S), .CO(ref_CO));
  TopModule dut_inst (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(dut_S), .CO(dut_CO));
  task check;
    begin
      samples=samples+1;
      if ({ref_S, ref_CO} !== {dut_S, dut_CO}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial A_in=0;
  initial B_in=0;
  initial C_1=0;
  initial begin
    #2;
    for (integer a_i=0;a_i<16;a_i=a_i+1)
      for (integer b_i=0;b_i<16;b_i=b_i+1)
        for (integer carry_i=0;carry_i<2;carry_i=carry_i+1) begin
          A_in=a_i; B_in=b_i; C_1=carry_i;
          #1; check;
        end
    repeat (800) begin
      #5;
      A_in=$urandom;
      B_in=$urandom;
      C_1=($urandom%4==0);
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
