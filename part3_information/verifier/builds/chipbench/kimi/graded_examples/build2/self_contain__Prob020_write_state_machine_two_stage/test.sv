`timescale 1ns/1ps
module tb;reg clk=0,rst,data;wire flag,rflag;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst,data,flag);RefModule refm(clk,rst,data,rflag);
task check;begin #1;samples=samples+1;if(flag!==rflag)errors=errors+1;end endtask
initial begin rst=0;data=0;#1;check;@(negedge clk);rst=1;
 for(i=0;i<400;i=i+1)begin data=(i%7<5);if(i>30)data=$urandom;if(i%89==0)rst=0;else rst=1;
  @(posedge clk);check;@(negedge clk);end $finish;end
initial begin #12000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
