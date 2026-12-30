`timescale 1ps/1ps
module tb;
  reg [7:0] in_A,in_B; reg [1:0] in_operation; logic [7:0] out_ref,out_dut;
  integer errors=0,samples=0,i;
  RefModule u_ref(.in_A,.in_B,.in_operation,.out_c(out_ref)); TopModule dut(.in_A,.in_B,.in_operation,.out_c(out_dut));
  initial begin
    for(i=0;i<2000;i++) begin
      in_A=$urandom&255; in_B=$urandom&255; in_operation=$urandom&3; #1 samples++;
      if(out_dut!==out_ref) errors++;
    end
    #1 $finish;
  end
  initial begin #10000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
