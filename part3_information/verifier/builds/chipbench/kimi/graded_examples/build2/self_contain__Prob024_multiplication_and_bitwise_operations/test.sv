`timescale 1ns/1ps
module tb;reg[7:0]A;wire[15:0]B,rB;integer errors=0,samples=0,i;
TopModule dut(A,B);RefModule refm(A,rB);
initial begin for(i=0;i<256;i=i+1)begin A=i;#1;samples=samples+1;if(B!==rB)errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
