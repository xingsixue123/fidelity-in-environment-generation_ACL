`timescale 1ns/1ps
module tb;reg clk=0,rst_n,valid_in;reg[7:0]data_in;wire valid_out;wire[15:0]data_out,rdata;wire rvalid;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,valid_in,data_in,valid_out,data_out);RefModule refm(clk,rst_n,valid_in,data_in,rvalid,rdata);
initial begin rst_n=0;valid_in=0;data_in=0;@(negedge clk);#1;samples=1;if({valid_out,data_out}!=={rvalid,rdata})errors=1;rst_n=1;
 for(i=0;i<500;i=i+1)begin valid_in=($urandom%4!=0);data_in=$urandom;if(i%127==0)rst_n=0;else rst_n=1;
  @(posedge clk);#1;samples=samples+1;if({valid_out,data_out}!=={rvalid,rdata})errors=errors+1;@(negedge clk);#1;samples=samples+1;
  if({valid_out,data_out}!=={rvalid,rdata})errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
