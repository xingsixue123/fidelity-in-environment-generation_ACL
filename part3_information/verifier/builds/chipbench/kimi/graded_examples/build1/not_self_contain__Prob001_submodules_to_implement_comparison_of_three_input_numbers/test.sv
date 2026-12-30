`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n;reg [7:0] a,b,c;wire [7:0] d,expected;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,a,b,c,expected);TopModule dut(clk,rst_n,a,b,c,d);
 task check;begin #1;samples=samples+1;if(d!==expected)errors=errors+1;end endtask
 initial begin
  rst_n=0;a=0;b=0;c=0;check;repeat(2)begin @(posedge clk);check;end
  @(negedge clk)rst_n=1;
  for(i=0;i<300;i=i+1)begin @(negedge clk);a=$urandom;b=$urandom;c=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;@(posedge clk);check;$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
module slave_mod(input clk,rst_n,input [7:0] a,b,output reg [7:0] c_out);
 always @(posedge clk or negedge rst_n)begin if(!rst_n)c_out<=0;else c_out<=(a<b)?a:b;end
endmodule
