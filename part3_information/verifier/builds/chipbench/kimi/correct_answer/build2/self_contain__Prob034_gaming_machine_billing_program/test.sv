`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,set=0,boost=0;reg[9:0]money=0;wire[9:0]remain,rremain;wire yellow,red,ryellow,rred;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rremain),.yellow(ryellow),.red(rred));TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain),.yellow(yellow),.red(red));
 always @(negedge clk)begin samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;set<=1;money<=20;
  @(posedge clk);set<=0;boost<=0;repeat(8)@(posedge clk);boost<=1;repeat(8)@(posedge clk);
  @(posedge clk);set<=1;money<=10'h3ff;@(posedge clk);set<=0;
  for(i=0;i<500;i=i+1)begin@(posedge clk);set<=$urandom_range(0,7)==0;boost<=$urandom;money<=$urandom;if(i==277)rst_n<=0;if(i==279)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
