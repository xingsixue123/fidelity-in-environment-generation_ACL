`timescale 1ns/1ps
module tb;reg clk=0,rst,d1,d2,sel;wire out1,out2,out3,rout1,rout2,rout3;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst,d1,d2,sel,out1,out2,out3);RefModule refm(clk,rst,d1,d2,sel,rout1,rout2,rout3);
task check;begin #1;samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end endtask
initial begin rst=0;d1=0;d2=0;sel=0;@(negedge clk);check;rst=1;
 for(i=0;i<600;i=i+1)begin d1=($urandom%3==0);d2=($urandom%3==0);sel=$urandom;if(i%137==0)rst=0;else rst=1;
  check;@(posedge clk);check;@(negedge clk);end $finish;end
initial begin #20000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
