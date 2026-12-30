`timescale 1ns/1ps
module tb;reg clk=0,rst_n,a;wire r,d;integer errors=0,samples=0,i;always #5 clk=~clk;RefModule x(clk,rst_n,a,r);TopModule y(clk,rst_n,a,d);
always@(posedge clk or negedge clk)begin#1;samples=samples+1;if(r!==d)errors=errors+1;end
initial begin rst_n=0;a=0;repeat(2)@(negedge clk);rst_n=1;for(i=0;i<1000;i=i+1)begin@(negedge clk);a=(i%37)<8?((8'h71>>(7-(i%8)))&1):$urandom;if(i==500)begin#2 rst_n=0;#2;if(r!==d)errors=errors+1;#1 rst_n=1;end end $finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
