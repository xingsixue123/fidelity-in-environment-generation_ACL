`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0;wire[3:0]gray_out,rgray_out;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.gray_out(rgray_out));TopModule dut(.clk(clk),.rst_n(rst_n),.gray_out(gray_out));
 always @(negedge clk)begin samples=samples+1;if(gray_out!==rgray_out)errors=errors+1;end
 initial begin repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;for(i=0;i<100;i=i+1)begin@(posedge clk);if(i==55)rst_n<=0;if(i==57)rst_n<=1;end repeat(3)@(posedge clk);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#5000;$display("TIMEOUT");$finish;end
endmodule
