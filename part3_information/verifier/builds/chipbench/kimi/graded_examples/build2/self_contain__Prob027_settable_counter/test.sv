`timescale 1ns/1ps
module tb;reg clk=0,rst_n,set;reg[3:0]set_num;wire zero;wire[3:0]number,rnumber;wire rzero;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero),.number(number));
RefModule refm(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(rzero),.number(rnumber));
initial begin rst_n=0;set=0;set_num=0;@(negedge clk);#1;samples=1;if({zero,number}!=={rzero,rnumber})errors=1;rst_n=1;
 for(i=0;i<400;i=i+1)begin set=($urandom%7==0);set_num=$urandom;if(i%103==0)rst_n=0;else rst_n=1;
  @(posedge clk);#1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;@(negedge clk);end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
