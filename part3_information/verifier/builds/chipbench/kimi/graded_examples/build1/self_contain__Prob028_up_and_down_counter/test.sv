`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,mode;wire [3:0] number,rnumber;wire zero,rzero;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst_n,mode,rnumber,rzero);TopModule dut(clk,rst_n,mode,number,zero);
 task check;begin #1;samples=samples+1;if({number,zero}!=={rnumber,rzero})errors=errors+1;end endtask
 initial begin rst_n=0;mode=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<300;i=i+1)begin @(negedge clk);mode=($urandom%4!=0);@(posedge clk);check;end @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
