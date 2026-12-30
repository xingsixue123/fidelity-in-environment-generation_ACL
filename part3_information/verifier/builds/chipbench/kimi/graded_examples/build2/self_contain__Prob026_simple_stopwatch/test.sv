`timescale 1ns/1ps
module tb;reg clk=0,rst_n;wire[5:0]second,minute,rsecond,rminute;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,second,minute);RefModule refm(clk,rst_n,rsecond,rminute);
initial begin rst_n=0;#1;samples=1;if({second,minute}!=={rsecond,rminute})errors=1;@(negedge clk);rst_n=1;
 for(i=0;i<3800;i=i+1)begin if(i==3700)rst_n=0;@(posedge clk);#1;samples=samples+1;if({second,minute}!=={rsecond,rminute})errors=errors+1;@(negedge clk);end $finish;end
initial begin #100000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
