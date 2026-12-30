`timescale 1ns/1ps
module tb;
 reg clk_fast=0;always #1 clk_fast=~clk_fast;reg clk_slow=0;always #10 clk_slow=~clk_slow;
 reg rst_n=0,data_in=0;wire data_out,rdata_out;integer errors=0,samples=0,i;
 RefModule refm(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(rdata_out));TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out));
 always @(negedge clk_slow)begin samples=samples+1;if(data_out!==rdata_out)errors=errors+1;end
 initial begin
  repeat(3)@(posedge clk_fast);#0.2 rst_n=1;
  for(i=0;i<8;i=i+1)begin
   @(posedge clk_fast);#0.2 data_in=1;repeat(2)@(posedge clk_fast);#0.2 data_in=0;repeat(24)@(posedge clk_fast);
  end
  #0.2 rst_n=0;#1;if(data_out!==0)errors=errors+1;repeat(3)@(posedge clk_fast);#0.2 rst_n=1;
  repeat(100)@(posedge clk_fast);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#5000;$display("TIMEOUT");$finish;end
endmodule
