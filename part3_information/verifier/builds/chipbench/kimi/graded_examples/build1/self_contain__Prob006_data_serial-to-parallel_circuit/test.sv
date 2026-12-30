`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,valid_a,data_a;wire ready_a,valid_b,rready_a,rvalid_b;wire [5:0] data_b,rdata_b;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,valid_a,data_a,rready_a,rvalid_b,rdata_b);TopModule dut(clk,rst_n,valid_a,data_a,ready_a,valid_b,data_b);
 task check;begin #1;samples=samples+1;if({ready_a,valid_b,data_b}!=={rready_a,rvalid_b,rdata_b})errors=errors+1;end endtask
 initial begin rst_n=0;valid_a=0;data_a=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<400;i=i+1)begin @(negedge clk);valid_a=($urandom%4!=0);data_a=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
