`timescale 1ns/1ps
module tb;
reg[31:0]SrcA,SrcB;reg[3:0]Operation;wire[31:0]r,d;integer errors=0,samples=0,i,op;
RefModule refm(SrcA,SrcB,Operation,r);TopModule dut(SrcA,SrcB,Operation,d);
initial begin for(op=0;op<16;op=op+1)if(op!=11)begin for(i=0;i<100;i=i+1)begin Operation=op;SrcA=$urandom;SrcB=$urandom;#1;samples=samples+1;if(r!==d)errors=errors+1;end end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
