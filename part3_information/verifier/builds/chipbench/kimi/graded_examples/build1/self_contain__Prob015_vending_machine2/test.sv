`timescale 1ns/1ps
module tb;
 reg clk=0,rst,d1,d2,sel;wire out1,out2,out3,rout1,rout2,rout3;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst,d1,d2,sel,rout1,rout2,rout3);TopModule dut(clk,rst,d1,d2,sel,out1,out2,out3);
 task check;begin #1;samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end endtask
 initial begin rst=0;d1=0;d2=0;sel=0;check;@(posedge clk);check;@(negedge clk)rst=1;
  for(i=0;i<400;i=i+1)begin @(negedge clk);d1=($urandom%4==0);d2=($urandom%4==0);sel=$urandom;check;@(posedge clk);check;end
  @(negedge clk)rst=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
