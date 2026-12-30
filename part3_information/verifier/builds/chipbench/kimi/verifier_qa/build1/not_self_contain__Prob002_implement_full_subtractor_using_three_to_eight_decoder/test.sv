`timescale 1ns/1ps
module tb;
reg A,B,Ci;wire dr,cr,dd,cd;integer errors=0,samples=0,i;
RefModule refm(A,B,Ci,dr,cr);TopModule dut(A,B,Ci,dd,cd);
initial begin for(i=0;i<8;i=i+1)begin {A,B,Ci}=i;#1;samples=samples+1;if({dr,cr}!=={dd,cd})errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
