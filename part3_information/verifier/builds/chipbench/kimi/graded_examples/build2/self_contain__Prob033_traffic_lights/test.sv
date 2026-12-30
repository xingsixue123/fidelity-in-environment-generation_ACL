`timescale 1ns/1ps
module tb;reg clk=0,rst_n,pass_request;wire[7:0]clock,rclock;wire red,yellow,green,rred,ryellow,rgreen;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,pass_request,clock,red,yellow,green);RefModule refm(clk,rst_n,pass_request,rclock,rred,ryellow,rgreen);
initial begin rst_n=0;pass_request=0;@(negedge clk);#1;samples=1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=1;rst_n=1;
 for(i=0;i<800;i=i+1)begin pass_request=($urandom%5==0);if(i%293==0)rst_n=0;else rst_n=1;
  @(posedge clk);#1;samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;@(negedge clk);end $finish;end
initial begin #25000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
