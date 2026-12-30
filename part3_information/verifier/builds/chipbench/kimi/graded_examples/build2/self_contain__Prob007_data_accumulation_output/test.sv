`timescale 1ns/1ps
module tb;reg clk=0,rst_n,valid_a,ready_b;reg[7:0]data_in;wire ready_a,valid_b;wire[9:0]data_out,rdata;wire rready,rvalid;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,data_in,valid_a,ready_b,ready_a,valid_b,data_out);RefModule refm(clk,rst_n,data_in,valid_a,ready_b,rready,rvalid,rdata);
initial begin rst_n=0;valid_a=0;ready_b=0;data_in=0;@(negedge clk);#1;samples=1;if({ready_a,valid_b,data_out}!=={rready,rvalid,rdata})errors=1;rst_n=1;
 for(i=0;i<800;i=i+1)begin valid_a=$urandom;ready_b=($urandom%3!=0);data_in=$urandom;if(i%173==0)rst_n=0;else rst_n=1;
  #1;samples=samples+1;if({ready_a,valid_b,data_out}!=={rready,rvalid,rdata})errors=errors+1;@(posedge clk);#1;samples=samples+1;
  if({ready_a,valid_b,data_out}!=={rready,rvalid,rdata})errors=errors+1;@(negedge clk);end $finish;end
initial begin #30000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
