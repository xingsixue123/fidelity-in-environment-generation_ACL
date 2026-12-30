`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  A;
  reg  B;
  reg  Ci;
  wire  ref_D, dut_D;
  wire  ref_Co, dut_Co;
  RefModule ref_inst (.A(A), .B(B), .Ci(Ci), .D(ref_D), .Co(ref_Co));
  TopModule dut_inst (.A(A), .B(B), .Ci(Ci), .D(dut_D), .Co(dut_Co));
  task check;
    begin
      samples=samples+1;
      if ({ref_D, ref_Co} !== {dut_D, dut_Co}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial A=0;
  initial B=0;
  initial Ci=0;
  initial begin
    #2;
    for (integer vec=0;vec<8;vec=vec+1) begin
      {A,B,Ci}=vec;
      #1; check;
    end
    repeat (800) begin
      #5;
      A=$urandom;
      B=$urandom;
      Ci=$urandom;
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
