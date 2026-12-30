`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,valid_in;reg [7:0] data_in;wire valid_out,rvalid_out;wire [15:0] data_out,rdata_out;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,valid_in,data_in,rvalid_out,rdata_out);TopModule dut(clk,rst_n,valid_in,data_in,valid_out,data_out);
 task check;begin #1;samples=samples+1;if({valid_out,data_out}!=={rvalid_out,rdata_out})errors=errors+1;end endtask
 always @(negedge clk)check;
 initial begin rst_n=0;valid_in=0;data_in=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<400;i=i+1)begin @(negedge clk);valid_in=($urandom%4!=0);data_in=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
