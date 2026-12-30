`timescale 1ps/1ps
module tb;
  logic [7:0] in_A,in_B;logic [1:0] in_operation;wire [7:0] out_c,rout_c;integer errors=0,samples=0,k;
  RefModule refm(in_A,in_B,in_operation,out_c);TopModule dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(rout_c));
  initial for(k=0;k<2000;k=k+1)begin in_A=$urandom;in_B=$urandom;in_operation=k;#1;samples=samples+1;if(out_c!==rout_c)errors=errors+1;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
