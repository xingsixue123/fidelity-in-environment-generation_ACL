`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,valid_a,ready_b;reg [7:0] data_in;wire ready_a,valid_b,rready_a,rvalid_b;wire [9:0] data_out,rdata_out;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,data_in,valid_a,ready_b,rready_a,rvalid_b,rdata_out);TopModule dut(clk,rst_n,data_in,valid_a,ready_b,ready_a,valid_b,data_out);
 task check;begin #1;samples=samples+1;if({ready_a,valid_b,data_out}!=={rready_a,rvalid_b,rdata_out})errors=errors+1;end endtask
 initial begin rst_n=0;valid_a=0;ready_b=0;data_in=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<500;i=i+1)begin @(negedge clk);valid_a=($urandom%5!=0);ready_b=($urandom%3!=0);data_in=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
