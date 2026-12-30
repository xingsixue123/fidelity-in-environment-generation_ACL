`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0;wire data,rdata;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.data(rdata));TopModule dut(.clk(clk),.rst_n(rst_n),.data(data));
 always @(negedge clk)begin samples=samples+1;if(data!==rdata)errors=errors+1;end
 initial begin repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;for(i=0;i<200;i=i+1)begin@(posedge clk);if(i==88)rst_n<=0;if(i==90)rst_n<=1;end repeat(3)@(posedge clk);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#10000;$display("TIMEOUT");$finish;end
endmodule
