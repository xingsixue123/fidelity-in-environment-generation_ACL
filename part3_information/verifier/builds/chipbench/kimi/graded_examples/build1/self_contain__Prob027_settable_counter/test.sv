`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,set;reg [3:0] set_num;wire zero,rzero;wire [3:0] number,rnumber;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst_n,set,set_num,rzero,rnumber);TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero),.number(number));
 task check;begin #1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;end endtask
 initial begin rst_n=0;set=0;set_num=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<300;i=i+1)begin @(negedge clk);set=($urandom%7==0);set_num=$urandom;@(posedge clk);check;end @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
