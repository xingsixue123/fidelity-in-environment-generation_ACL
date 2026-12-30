`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,data,data_valid;wire match,expected;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,data,data_valid,expected);TopModule dut(clk,rst_n,data,data_valid,match);
 task check;begin #1;samples=samples+1;if(match!==expected)errors=errors+1;end endtask
 task send(input v,input valid);begin @(negedge clk)data=v;data_valid=valid;@(posedge clk);check;end endtask
 initial begin rst_n=0;data=0;data_valid=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  send(0,1);send(1,0);send(1,1);send(1,1);send(0,1);send(0,0);send(0,1);send(1,1);send(1,1);send(0,1);
  for(i=0;i<400;i=i+1)begin data=$urandom;data_valid=($urandom%4!=0);send(data,data_valid);end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
