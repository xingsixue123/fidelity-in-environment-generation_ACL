`timescale 1ps/1ps
module tb;
  logic [3:0] A_in,B_in;logic C_1;wire [3:0] S,rS;wire CO,rCO;integer errors=0,samples=0,k;
  RefModule refm(A_in,B_in,C_1,S,CO);TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(rS),.CO(rCO));
  initial for(k=0;k<512;k=k+1)begin {A_in,B_in,C_1}=k;#1;samples=samples+1;if({S,CO}!=={rS,rCO})errors=errors+1;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
