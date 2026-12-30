`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,set,boost;reg [9:0] money;wire [9:0] remain,rremain;wire yellow,red,ryellow,rred;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst_n,money,set,boost,rremain,ryellow,rred);TopModule dut(clk,rst_n,money,set,boost,remain,yellow,red);
 task check;begin #1;samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;end endtask
 initial begin rst_n=0;set=0;boost=0;money=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<400;i=i+1)begin @(negedge clk);set=($urandom%6==0);boost=$urandom;money=$urandom;@(posedge clk);check;end @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
