`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [7:0] A;
  wire [15:0] ref_B, dut_B;
  RefModule ref_inst (.A(A), .B(ref_B));
  TopModule dut_inst (.A(A), .B(dut_B));
  task check;
    begin
      samples=samples+1;
      if ({ref_B} !== {dut_B}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial A=0;
  initial begin
    #2;
    for (integer vec=0;vec<256;vec=vec+1) begin
      A=vec;
      #1; check;
    end
    repeat (800) begin
      #5;
      A=$urandom;
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
