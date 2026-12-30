`timescale 1ns/1ps
module tb;reg clk=0,rst_n,valid_a,data_a;wire ready_a,valid_b;wire[5:0]data_b,rdata;wire rready,rvalid;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,valid_a,data_a,ready_a,valid_b,data_b);RefModule refm(clk,rst_n,valid_a,data_a,rready,rvalid,rdata);
initial begin rst_n=0;valid_a=0;data_a=0;@(negedge clk);#1;samples=1;if({ready_a,valid_b,data_b}!=={rready,rvalid,rdata})errors=1;rst_n=1;
 for(i=0;i<500;i=i+1)begin valid_a=($urandom%4!=0);data_a=$urandom;if(i%127==0)rst_n=0;else rst_n=1;
  @(posedge clk);#1;samples=samples+1;if({ready_a,valid_b,data_b}!=={rready,rvalid,rdata})errors=errors+1;@(negedge clk);end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
