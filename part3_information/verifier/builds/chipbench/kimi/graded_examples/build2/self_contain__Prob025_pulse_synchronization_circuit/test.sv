`timescale 1ns/1ps
module tb;reg clk_fast=0,clk_slow=0,rst_n,data_in;wire data_out,rdata;integer errors=0,samples=0,i;
always #1 clk_fast=~clk_fast;always #10 clk_slow=~clk_slow;
TopModule dut(clk_fast,clk_slow,rst_n,data_in,data_out);RefModule refm(clk_fast,clk_slow,rst_n,data_in,rdata);
initial begin rst_n=0;data_in=0;#3;rst_n=1;
 for(i=0;i<40;i=i+1)begin repeat(20)@(negedge clk_fast);data_in=1;repeat(2)@(negedge clk_fast);data_in=0;
  if(i==17)begin rst_n=0;repeat(3)@(negedge clk_fast);rst_n=1;end end
 #100;$finish;end
initial begin #0.2;forever begin #0.3;samples=samples+1;if(data_out!==rdata)errors=errors+1;end end
initial begin #5000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
