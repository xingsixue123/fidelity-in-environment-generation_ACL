`timescale 1ns/1ps
module tb;reg clk=0,rst_n,a;wire match,rmatch;integer errors=0,samples=0,i;reg[7:0]p;always #5 clk=~clk;
TopModule dut(clk,rst_n,a,match);RefModule refm(clk,rst_n,a,rmatch);
task check;begin #1;samples=samples+1;if(match!==rmatch)errors=errors+1;end endtask
initial begin rst_n=0;a=0;p=8'h71;@(negedge clk);#1;check;rst_n=1;
 for(i=0;i<500;i=i+1)begin a=$urandom;if(i>=20&&i<28)a=p[7-(i-20)];
  @(posedge clk);check;@(negedge clk);end $finish;end
initial begin #15000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
