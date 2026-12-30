`timescale 1ns/1ps
module slave_mod(input clk,rst_n,input[7:0]a,b,output reg[7:0]c_out);
always @(posedge clk or negedge rst_n)if(!rst_n)c_out<=0;else c_out<=(a<b)?a:b;
endmodule
module tb;reg clk=0,rst_n;reg[7:0]a,b,c;wire[7:0]d,rd;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,a,b,c,d);RefModule refm(clk,rst_n,a,b,c,rd);
task check;begin #1;samples=samples+1;if(d!==rd)errors=errors+1;end endtask
initial begin rst_n=0;a=0;b=0;c=0;#1;check;repeat(2)begin @(posedge clk);check;end
 @(negedge clk);rst_n=1;for(i=0;i<300;i=i+1)begin a=$urandom;b=$urandom;c=$urandom;
 if(i%47==0)rst_n=0;else rst_n=1;@(posedge clk);check;@(negedge clk);end $finish;end
initial begin #10000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
