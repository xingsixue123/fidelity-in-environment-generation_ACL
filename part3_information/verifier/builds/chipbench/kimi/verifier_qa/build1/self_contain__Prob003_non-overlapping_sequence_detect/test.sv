`timescale 1ns/1ps
module tb;reg clk=0,rst_n,data;wire mr,nr,md,nd;integer errors=0,samples=0,i,j;reg[5:0]w;always #5 clk=~clk;RefModule x(clk,rst_n,data,mr,nr);TopModule y(clk,rst_n,data,md,nd);always@(posedge clk or negedge clk)begin#1;samples=samples+1;if({mr,nr}!=={md,nd})errors=errors+1;end
initial begin rst_n=0;data=0;repeat(2)@(negedge clk);rst_n=1;for(j=0;j<150;j=j+1)begin w=(j%4==0)?6'b011100:$urandom;for(i=5;i>=0;i=i-1)begin@(negedge clk);data=w[i];end end $finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
