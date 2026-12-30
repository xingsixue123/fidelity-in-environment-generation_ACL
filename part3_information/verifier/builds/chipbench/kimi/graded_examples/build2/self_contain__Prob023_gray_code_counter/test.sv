`timescale 1ns/1ps
module tb;reg clk=0,rst_n;wire[3:0]gray_out,rgray;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,gray_out);RefModule refm(clk,rst_n,rgray);
task check;begin #1;samples=samples+1;if(gray_out!==rgray)errors=errors+1;end endtask
initial begin rst_n=0;#1;check;@(negedge clk);rst_n=1;
 for(i=0;i<160;i=i+1)begin if(i%53==0)rst_n=0;else rst_n=1;@(posedge clk);check;@(negedge clk);end $finish;end
initial begin #5000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
