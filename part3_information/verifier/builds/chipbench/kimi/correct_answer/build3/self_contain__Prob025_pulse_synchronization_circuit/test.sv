`timescale 1ns/1ps
module tb;
  reg clk_fast=0,clk_slow=0;always #5 clk_fast=~clk_fast;always #50 clk_slow=~clk_slow;
  reg rst_n,data_in;wire data_out,rdata_out;integer errors=0,samples=0,i;reg checking=0;
  RefModule refdut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(rdata_out));TopModule dut(.*);
  always @(posedge clk_fast or posedge clk_slow)if(checking)begin #1;samples=samples+1;if(data_out!==rdata_out)errors=errors+1;end
  initial begin
    rst_n=0;data_in=0;#2;checking=1;#1;samples=samples+1;if(data_out!==rdata_out)errors=errors+1;#20;rst_n=1;
    for(i=0;i<500;i=i+1)begin @(negedge clk_fast);data_in=(i%37==3||i%37==4);if(i==211)rst_n=0;if(i==214)rst_n=1;end
    @(negedge clk_fast);data_in=0;repeat(4)@(posedge clk_slow);#2;$finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
