`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,a;wire match,expected;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,a,expected);TopModule dut(clk,rst_n,a,match);
 task check;begin #1;samples=samples+1;if(match!==expected)errors=errors+1;end endtask
 task send(input [7:0] v);integer j;begin for(j=7;j>=0;j=j-1)begin @(negedge clk)a=v[j];@(posedge clk);check;end end endtask
 initial begin rst_n=0;a=0;@(posedge clk);check;@(negedge clk)rst_n=1;
  send(8'h71);send(8'h71);send(8'h00);for(i=0;i<300;i=i+1)begin @(negedge clk)a=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
