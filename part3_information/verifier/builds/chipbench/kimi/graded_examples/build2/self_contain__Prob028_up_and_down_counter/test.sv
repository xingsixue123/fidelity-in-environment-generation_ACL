`timescale 1ns/1ps
module tb;reg clk=0,rst_n,mode;wire[3:0]number,rnumber;wire zero,rzero;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,mode,number,zero);RefModule refm(clk,rst_n,mode,rnumber,rzero);
initial begin rst_n=0;mode=1;@(negedge clk);#1;samples=1;if({number,zero}!=={rnumber,rzero})errors=1;rst_n=1;
 for(i=0;i<300;i=i+1)begin mode=(i/13)%2;if(i%79==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;
  if({number,zero}!=={rnumber,rzero})errors=errors+1;@(negedge clk);end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
