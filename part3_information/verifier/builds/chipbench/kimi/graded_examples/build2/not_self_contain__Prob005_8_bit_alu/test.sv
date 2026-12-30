`timescale 1ns/1ps
module tb;reg[7:0]in_A,in_B;reg[1:0]in_operation;wire[7:0]out_c,rout;integer errors=0,samples=0,i,j;
TopModule dut(in_A,in_B,in_operation,out_c);RefModule refm(in_A,in_B,in_operation,rout);
initial begin for(i=0;i<4;i=i+1)for(j=0;j<3000;j=j+1)begin in_A=$urandom;in_B=$urandom;in_operation=i;
 #1;samples=samples+1;if(out_c!==rout)errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
