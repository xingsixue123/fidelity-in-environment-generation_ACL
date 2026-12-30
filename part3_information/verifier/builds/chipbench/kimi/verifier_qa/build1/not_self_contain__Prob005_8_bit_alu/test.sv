`timescale 1ns/1ps
module tb;
reg[7:0]in_A,in_B;reg[1:0]in_operation;wire[7:0]r,d;integer errors=0,samples=0,i;
RefModule refm(in_A,in_B,in_operation,r);TopModule dut(in_A,in_B,in_operation,d);
initial begin for(i=0;i<2000;i=i+1)begin in_A=$urandom;in_B=$urandom;in_operation=$urandom;#1;samples=samples+1;if(r!==d)errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
