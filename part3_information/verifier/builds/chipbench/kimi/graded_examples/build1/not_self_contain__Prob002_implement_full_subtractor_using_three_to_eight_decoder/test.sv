`timescale 1ns/1ps
module tb;
 reg A,B,Ci;wire D,Co,rD,rCo;integer errors=0,samples=0,i;
 RefModule refd(A,B,Ci,rD,rCo);TopModule dut(A,B,Ci,D,Co);
 initial begin for(i=0;i<8;i=i+1)begin {A,B,Ci}=i;#1;samples=samples+1;if({D,Co}!=={rD,rCo})errors=errors+1;end $finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
