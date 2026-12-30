`timescale 1ns/1ps
module tb;reg clk=0,rst_n,valid_in;reg[23:0]data_in;wire vr,vd;wire[127:0]r,d;integer errors=0,samples=0,i;always #5 clk=~clk;RefModule x(clk,rst_n,valid_in,data_in,vr,r);TopModule y(clk,rst_n,valid_in,data_in,vd,d);always@(posedge clk or negedge clk)begin#1;samples=samples+1;if({vr,r}!=={vd,d})errors=errors+1;end
initial begin rst_n=0;valid_in=0;data_in=0;repeat(2)@(negedge clk);rst_n=1;for(i=0;i<1800;i=i+1)begin@(negedge clk);valid_in=($urandom%5)!=0;data_in=$urandom;end $finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
