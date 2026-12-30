`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,mode=1;wire[3:0]number,rnumber;wire zero,rzero;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.mode(mode),.number(rnumber),.zero(rzero));TopModule dut(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number),.zero(zero));
 always @(negedge clk)begin samples=samples+1;if({number,zero}!=={rnumber,rzero})errors=errors+1;end
 initial begin repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;repeat(25)@(posedge clk);mode<=0;repeat(25)@(posedge clk);for(i=0;i<200;i=i+1)begin@(posedge clk);mode<=$urandom;if(i==111)rst_n<=0;if(i==113)rst_n<=1;end repeat(3)@(posedge clk);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#10000;$display("TIMEOUT");$finish;end
endmodule
