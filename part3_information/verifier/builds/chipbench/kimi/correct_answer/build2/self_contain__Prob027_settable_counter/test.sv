`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,set=0;reg[3:0]set_num=0;wire zero,rzero;wire[3:0]number,rnumber;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(rzero),.number(rnumber));TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero),.number(number));
 always @(negedge clk)begin samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;end
 initial begin repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;for(i=0;i<300;i=i+1)begin@(posedge clk);set<=$urandom_range(0,7)==0;set_num<=$urandom;if(i==177)rst_n<=0;if(i==179)rst_n<=1;end repeat(3)@(posedge clk);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#10000;$display("TIMEOUT");$finish;end
endmodule
