`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,data;wire match,not_match,rmatch,rnot_match;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,data,rmatch,rnot_match);TopModule dut(clk,rst_n,data,match,not_match);
 task check;begin #1;samples=samples+1;if({match,not_match}!=={rmatch,rnot_match})errors=errors+1;end endtask
 task send(input [5:0] v);integer j;begin for(j=5;j>=0;j=j-1)begin @(negedge clk)data=v[j];@(posedge clk);check;end end endtask
 initial begin rst_n=0;data=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;check;
  send(6'b011100);send(6'b111100);send(6'b011101);send(6'b011100);
  for(i=0;i<300;i=i+1)begin @(negedge clk)data=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
