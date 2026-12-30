`timescale 1ps/1ps
module tb;
  logic [7:0] A;wire [15:0] B,rB;integer errors=0,samples=0,k;
  RefModule refm(A,B);TopModule dut(.A(A),.B(rB));
  initial for(k=0;k<256;k=k+1)begin A=k;#1;samples=samples+1;if(B!==rB)errors=errors+1;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
