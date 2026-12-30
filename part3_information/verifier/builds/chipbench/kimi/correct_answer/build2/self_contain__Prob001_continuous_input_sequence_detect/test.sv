`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,a=0;wire match,rmatch;integer errors=0,samples=0,i,j;
 reg[7:0]pat;RefModule refm(.clk(clk),.rst_n(rst_n),.a(a),.match(rmatch));TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.match(match));
 always @(negedge clk)begin samples=samples+1;if(match!==rmatch)errors=errors+1;end
 initial begin
  pat=8'b01110001;repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  for(j=0;j<3;j=j+1)begin for(i=7;i>=0;i=i-1)begin@(posedge clk);a<=pat[i];end repeat(2)@(posedge clk);a<=0;repeat(2)@(posedge clk);end
  for(i=0;i<500;i=i+1)begin@(posedge clk);a<=$urandom;if(i==271)rst_n<=0;if(i==272)rst_n<=1;end
  repeat(2)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
