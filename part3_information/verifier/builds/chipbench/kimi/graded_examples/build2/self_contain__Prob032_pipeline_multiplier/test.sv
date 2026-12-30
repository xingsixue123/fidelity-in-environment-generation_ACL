`timescale 1ns/1ps
module tb;reg clk=0,rst_n;reg[3:0]mul_a,mul_b;wire[7:0]mul_out,rmul;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,mul_a,mul_b,mul_out);RefModule refm(clk,rst_n,mul_a,mul_b,rmul);
initial begin rst_n=0;mul_a=0;mul_b=0;@(negedge clk);#1;samples=1;if(mul_out!==rmul)errors=1;rst_n=1;
 for(i=0;i<500;i=i+1)begin mul_a=$urandom;mul_b=$urandom;if(i%127==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;
  if(mul_out!==rmul)errors=errors+1;@(negedge clk);end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
