`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0;reg[7:0]a=0,b=0,c=0;wire[7:0]d,rd;
 integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(rd));TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d));
 always @(negedge clk)begin samples=samples+1;if(d!==rd)errors=errors+1;end
 initial begin
  #1;samples=samples+1;if(d!==rd)errors=errors+1;
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  @(posedge clk);a<=200;b<=100;c<=150;
  @(posedge clk);a<=7;b<=9;c<=8;
  for(i=0;i<400;i=i+1)begin@(posedge clk);a<=$urandom;b<=$urandom;c<=$urandom;if(i==177)rst_n<=0;if(i==179)rst_n<=1;end
  repeat(2)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
