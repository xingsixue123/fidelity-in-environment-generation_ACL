`timescale 1ns/1ps
module tb;reg[3:0]A_in,B_in;reg C_1;wire[3:0]S,rS;wire CO,rCO;integer errors=0,samples=0,i;
TopModule dut(A_in,B_in,C_1,S,CO);RefModule refm(A_in,B_in,C_1,rS,rCO);
initial begin for(i=0;i<512;i=i+1)begin {A_in,B_in,C_1}=i;#1;samples=samples+1;if({S,CO}!=={rS,rCO})errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
