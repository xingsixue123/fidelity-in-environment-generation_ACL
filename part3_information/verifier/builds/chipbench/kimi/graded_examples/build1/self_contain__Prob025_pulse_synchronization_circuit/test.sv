`timescale 1ns/1ps
module tb;
 reg clk_fast=0,clk_slow=0,rst_n,data_in;wire data_out,expected;integer errors=0,samples=0,i;
 always #5 clk_fast=~clk_fast;always #50 clk_slow=~clk_slow;
 RefModule refd(clk_fast,clk_slow,rst_n,data_in,expected);TopModule dut(clk_fast,clk_slow,rst_n,data_in,data_out);
 task check;begin #1;samples=samples+1;if(data_out!==expected)errors=errors+1;end endtask
 always @(posedge clk_slow)check;
 initial begin rst_n=0;data_in=0;#1;check;#23 rst_n=1;
  for(i=0;i<8;i=i+1)begin repeat(12)@(posedge clk_fast);@(negedge clk_fast)data_in=1;@(posedge clk_fast);@(negedge clk_fast)data_in=0;end
  repeat(10)@(posedge clk_slow);rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
