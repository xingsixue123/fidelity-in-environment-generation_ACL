`timescale 1ps/1ps
module tb;
  logic clk_fast=0,clk_slow=0,rst_n,data_in;wire data_out,rdata_out;integer errors=0,samples=0,k;
  always #5 clk_fast=~clk_fast;always #50 clk_slow=~clk_slow;
  RefModule refm(clk_fast,clk_slow,rst_n,data_in,data_out);TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(rdata_out));
  always@(posedge clk_fast or posedge clk_slow or negedge rst_n)begin#1;samples=samples+1;if(data_out!==rdata_out)errors=errors+1;end
  initial begin rst_n=0;data_in=0;#17;rst_n=1;
    for(k=0;k<150;k=k+1)begin@(negedge clk_fast);data_in=(k%23==0)||(k%47==0);if(k==90)begin rst_n=0;#2;rst_n=1;end end
    #500;$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
