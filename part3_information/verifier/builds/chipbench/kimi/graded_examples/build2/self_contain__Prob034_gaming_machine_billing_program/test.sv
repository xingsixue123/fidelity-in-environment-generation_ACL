`timescale 1ns/1ps
module tb;reg clk=0,rst_n,set,boost;reg[9:0]money;wire[9:0]remain,rremain;wire yellow,red,ryellow,rred;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,money,set,boost,remain,yellow,red);RefModule refm(clk,rst_n,money,set,boost,rremain,ryellow,rred);
initial begin rst_n=0;money=0;set=0;boost=0;@(negedge clk);#1;samples=1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=1;rst_n=1;
 for(i=0;i<1000;i=i+1)begin money=$urandom;set=($urandom%4==0);boost=$urandom;if(i%211==0)rst_n=0;else rst_n=1;
  @(posedge clk);#1;samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;@(negedge clk);end $finish;end
initial begin #30000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
