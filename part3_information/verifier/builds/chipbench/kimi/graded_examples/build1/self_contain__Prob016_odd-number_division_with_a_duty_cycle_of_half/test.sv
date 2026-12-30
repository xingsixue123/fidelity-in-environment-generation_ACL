`timescale 1ns/1ps
module tb;
 reg clk_in=0,rst;wire clk_out7,expected;integer errors=0,samples=0,i;always #5 clk_in=~clk_in;
 RefModule refd(rst,clk_in,expected);TopModule dut(rst,clk_in,clk_out7);
 task check;begin #1;samples=samples+1;if(clk_out7!==expected)errors=errors+1;end endtask
 initial begin rst=0;check;repeat(2)begin @(posedge clk_in);check;end @(negedge clk_in)rst=1;
  for(i=0;i<100;i=i+1)begin @(posedge clk_in);check;@(negedge clk_in);check;end rst=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
