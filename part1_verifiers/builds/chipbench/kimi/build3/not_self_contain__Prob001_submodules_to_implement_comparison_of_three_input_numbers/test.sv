`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n;logic[7:0]a,b,c;wire[7:0]d,rd;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,a,b,c,d);TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(rd));
  always@(posedge clk)begin#1;samples=samples+1;if(d!==rd)errors=errors+1;end
  initial begin rst_n=1;a=0;b=0;c=0;#1 rst_n=0;#2;samples=samples+1;if(d!==rd)errors=errors+1;
    @(negedge clk);rst_n=1;a=10;b=20;c=30;
    for(k=0;k<500;k=k+1)begin@(negedge clk);a=$urandom;b=$urandom;c=$urandom;if(k%89==0)rst_n=0;else rst_n=1;end
    @(negedge clk);$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
