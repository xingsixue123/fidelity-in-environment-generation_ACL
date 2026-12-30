`timescale 1ns/1ps
module tb;reg clk=0,rst_n;wire data,rdata;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,data);RefModule refm(clk,rst_n,rdata);
initial begin rst_n=0;#1;samples=1;if(data!==rdata)errors=1;@(negedge clk);rst_n=1;
 for(i=0;i<100;i=i+1)begin if(i%31==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;if(data!==rdata)errors=errors+1;@(negedge clk);end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
