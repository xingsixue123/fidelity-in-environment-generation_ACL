`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,mode;wire[3:0]number,rnumber;wire zero,rzero;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,mode,number,zero);TopModule dut(.clk(clk),.rst_n(rst_n),.mode(mode),.number(rnumber),.zero(rzero));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({number,zero}!=={rnumber,rzero})errors=errors+1;end
  initial begin rst_n=0;mode=1;@(negedge clk);rst_n=1;repeat(15)@(negedge clk);mode=0;repeat(15)@(negedge clk);
    for(k=0;k<500;k=k+1)begin mode=$urandom;if(k%109==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
