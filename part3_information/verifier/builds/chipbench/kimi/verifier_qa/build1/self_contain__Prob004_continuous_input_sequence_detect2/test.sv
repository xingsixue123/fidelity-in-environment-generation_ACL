`timescale 1ns/1ps
module tb;reg clk=0,rst_n,data,data_valid;wire r,d;integer errors=0,samples=0,i;always #5 clk=~clk;RefModule x(clk,rst_n,data,data_valid,r);TopModule y(clk,rst_n,data,data_valid,d);always@(posedge clk or negedge clk)begin#1;samples=samples+1;if(r!==d)errors=errors+1;end
initial begin rst_n=0;data=0;data_valid=0;repeat(2)@(negedge clk);rst_n=1;for(i=0;i<2000;i=i+1)begin@(negedge clk);data=$urandom;data_valid=($urandom%5)!=0;end $finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
