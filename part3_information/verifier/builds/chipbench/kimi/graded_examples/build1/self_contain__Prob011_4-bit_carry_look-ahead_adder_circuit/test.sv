`timescale 1ns/1ps
module tb;
 reg [3:0] A_in,B_in;reg C_1;wire [3:0] S,rS;wire CO,rCO;integer errors=0,samples=0,a,b,c;
 RefModule refd(A_in,B_in,C_1,rS,rCO);TopModule dut(A_in,B_in,C_1,S,CO);
 initial begin for(a=0;a<16;a=a+1)for(b=0;b<16;b=b+1)for(c=0;c<2;c=c+1)begin A_in=a;B_in=b;C_1=c;#1;samples=samples+1;if({S,CO}!=={rS,rCO})errors=errors+1;end $finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
