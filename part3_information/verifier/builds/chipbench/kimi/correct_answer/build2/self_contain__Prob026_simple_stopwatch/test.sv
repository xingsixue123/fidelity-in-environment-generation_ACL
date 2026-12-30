`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0;wire[5:0]second,minute,rsecond,rminute;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.second(rsecond),.minute(rminute));TopModule dut(.clk(clk),.rst_n(rst_n),.second(second),.minute(minute));
 always @(negedge clk)begin samples=samples+1;if({second,minute}!=={rsecond,rminute})errors=errors+1;end
 initial begin repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;for(i=0;i<3800;i=i+1)begin@(posedge clk);if(i==177)rst_n<=0;if(i==179)rst_n<=1;end repeat(3)@(posedge clk);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
