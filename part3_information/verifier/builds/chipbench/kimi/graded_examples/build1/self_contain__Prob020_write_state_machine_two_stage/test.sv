`timescale 1ns/1ps
module tb;
 reg clk=0,rst,data;wire flag,expected;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst,data,expected);TopModule dut(clk,rst,data,flag);
 task check;begin #1;samples=samples+1;if(flag!==expected)errors=errors+1;end endtask
 initial begin rst=0;data=0;check;@(posedge clk);check;@(negedge clk)rst=1;
  for(i=0;i<300;i=i+1)begin @(negedge clk)data=$urandom;@(posedge clk);check;end @(negedge clk)rst=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
