`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,a;wire match,rmatch;integer errors=0,samples=0,i;
  reg [8:0] pattern=9'b011101110;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.a(a),.match(rmatch));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(match!==rmatch)errors=errors+1;end endtask
  initial begin rst_n=0;a=0;#1;samples=samples+1;if(match!==rmatch)errors=errors+1;tick;rst_n=1;
    for(i=8;i>=0;i=i-1)begin a=pattern[i];tick;end tick;tick;tick;
    for(i=0;i<500;i=i+1)begin a=$urandom;if(i%79==0)rst_n=0;else if(i%79==1)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
