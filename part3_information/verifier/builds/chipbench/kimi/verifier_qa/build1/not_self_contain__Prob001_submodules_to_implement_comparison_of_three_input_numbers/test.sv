`timescale 1ns/1ps
module tb;
reg clk=0,rst_n;reg[7:0]a,b,c;wire[7:0]r,d;integer errors=0,samples=0,i;always #5 clk=~clk;
RefModule refm(clk,rst_n,a,b,c,r);TopModule dut(clk,rst_n,a,b,c,d);
always @(posedge clk or negedge clk)begin#1;if(!$isunknown(r))begin samples=samples+1;if(r!==d)errors=errors+1;end end
initial begin rst_n=0;a=0;b=0;c=0;repeat(2)@(negedge clk);rst_n=1;for(i=0;i<1000;i=i+1)begin @(negedge clk);a=$urandom;b=$urandom;c=$urandom;if(i==400)begin #1 rst_n=0;#2;if(r!==d)errors=errors+1;#2 rst_n=1;end end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
