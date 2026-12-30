`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n;reg [3:0] mul_a,mul_b;wire [7:0] mul_out,expected;integer errors=0,samples=0,i,j;always #5 clk=~clk;
 RefModule refd(clk,rst_n,mul_a,mul_b,expected);TopModule dut(clk,rst_n,mul_a,mul_b,mul_out);
 task check;begin #1;samples=samples+1;if(mul_out!==expected)errors=errors+1;end endtask
 initial begin rst_n=0;mul_a=0;mul_b=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<16;i=i+1)for(j=0;j<16;j=j+1)begin @(negedge clk)mul_a=i;mul_b=j;@(posedge clk);check;end @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
