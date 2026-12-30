`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,a=0;wire match,rmatch;integer errors=0,samples=0,i,j;reg[8:0]pat;
 RefModule refm(.clk(clk),.rst_n(rst_n),.a(a),.match(rmatch));TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.match(match));
 always @(negedge clk)begin samples=samples+1;if(match!==rmatch)errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  for(j=0;j<8;j=j+1)begin pat={3'b011,j[2:0],3'b110};for(i=8;i>=0;i=i-1)begin@(posedge clk);a<=pat[i];end end
  for(i=0;i<500;i=i+1)begin@(posedge clk);a<=$urandom;if(i==303)rst_n<=0;if(i==304)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
