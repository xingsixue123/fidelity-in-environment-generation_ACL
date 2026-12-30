`timescale 1ns/1ps
module tb;
 reg clk=0,rst,data;wire flag,expected;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst,data,expected);TopModule dut(clk,rst,data,flag);
 task check;begin #1;samples=samples+1;if(flag!==expected)errors=errors+1;end endtask
 task send(input [7:0] v);integer j;begin for(j=7;j>=0;j=j-1)begin @(negedge clk)data=v[j];@(posedge clk);check;end end endtask
 initial begin rst=0;data=0;check;@(posedge clk);check;@(negedge clk)rst=1;send(8'b10110111);send(8'b10111011);
  for(i=0;i<400;i=i+1)begin @(negedge clk)data=$urandom;@(posedge clk);check;end @(negedge clk)rst=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
