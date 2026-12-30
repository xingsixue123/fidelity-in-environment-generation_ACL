`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,pass_request;wire [7:0] clock,rclock;wire red,yellow,green,rred,ryellow,rgreen;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst_n,pass_request,rclock,rred,ryellow,rgreen);TopModule dut(clk,rst_n,pass_request,clock,red,yellow,green);
 task check;begin #1;samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;end endtask
 initial begin rst_n=0;pass_request=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<200;i=i+1)begin @(negedge clk)pass_request=($urandom%11==0);@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
