`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,data=0;wire match,not_match,rmatch,rnot_match;integer errors=0,samples=0,i,j;reg[5:0]word;
 RefModule refm(.clk(clk),.rst_n(rst_n),.data(data),.match(rmatch),.not_match(rnot_match));TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.match(match),.not_match(not_match));
 always @(negedge clk)begin samples=samples+1;if({match,not_match}!=={rmatch,rnot_match})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  for(j=0;j<64;j=j+1)begin word=j;for(i=5;i>=0;i=i-1)begin@(posedge clk);data<=word[i];end end
  for(j=0;j<30;j=j+1)begin for(i=0;i<6;i=i+1)begin@(posedge clk);data<=$urandom;end end
  @(posedge clk);rst_n<=0;#1;if({match,not_match}!==0)errors=errors+1;@(posedge clk);rst_n<=1;
  repeat(8)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
