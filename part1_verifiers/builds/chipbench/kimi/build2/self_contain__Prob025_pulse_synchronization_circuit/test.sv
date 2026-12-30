`timescale 1ns/1ps
module tb;logic clk_fast=0,clk_slow=0;always #5 clk_fast=~clk_fast;always #50 clk_slow=~clk_slow;logic rst_n,data_in;wire data_out,rdata_out;integer errors=0,samples=0,i;
    RefModule refm(.*,.data_out(rdata_out));TopModule dut(.*);
    initial begin rst_n=0;data_in=0;#12;rst_n=1;
        for(i=0;i<12;i=i+1)begin repeat(15)@(negedge clk_fast);data_in=1;@(negedge clk_fast);data_in=0;end
        repeat(10)@(negedge clk_fast);#1 rst_n=0;#2;@(negedge clk_fast);$finish;end
    always @(posedge clk_fast or posedge clk_slow)begin #1;samples=samples+1;if(data_out!==rdata_out)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(data_out!==rdata_out)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
