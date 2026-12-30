`timescale 1ns/1ps
module tb;reg clk=0,rst_n,data,data_valid;wire match,rmatch;integer errors=0,samples=0,i;reg[3:0]p;always #5 clk=~clk;
TopModule dut(clk,rst_n,data,data_valid,match);RefModule refm(clk,rst_n,data,data_valid,rmatch);
task check;begin #1;samples=samples+1;if(match!==rmatch)errors=errors+1;end endtask
initial begin rst_n=0;data=0;data_valid=0;p=4'b0110;#1;check;@(negedge clk);rst_n=1;
 for(i=0;i<600;i=i+1)begin data=$urandom;data_valid=($urandom%4!=0);if(i<12)begin data=p[3-(i%4)];data_valid=(i%5!=3);end
  if(i%149==0)rst_n=0;else rst_n=1;@(posedge clk);check;@(negedge clk);end $finish;end
initial begin #20000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
