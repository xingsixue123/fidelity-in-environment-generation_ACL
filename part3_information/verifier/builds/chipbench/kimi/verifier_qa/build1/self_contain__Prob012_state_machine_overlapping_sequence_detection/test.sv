`timescale 1ns/1ps
module tb;reg clk=0,rst,data;wire r,d;integer errors=0,samples=0,i;reg[7:0]w;always #5 clk=~clk;RefModule x(clk,rst,data,r);TopModule y(clk,rst,data,d);always@(posedge clk or negedge clk)begin#1;samples=samples+1;if(r!==d)errors=errors+1;end
initial begin rst=0;data=0;repeat(2)@(negedge clk);rst=1;w=8'b10110111;for(i=7;i>=0;i=i-1)begin@(negedge clk);data=w[i];end for(i=0;i<1500;i=i+1)begin@(negedge clk);data=$urandom;end $finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
