`timescale 1ns/1ps
module tb;reg clk_in=0,rst;wire clk_out,rclk;integer errors=0,samples=0,i;always #5 clk_in=~clk_in;
TopModule dut(clk_in,rst,clk_out);RefModule refm(clk_in,rst,rclk);
initial begin rst=0;@(negedge clk_in);#1;samples=1;if(clk_out!==rclk)errors=1;rst=1;
 for(i=0;i<500;i=i+1)begin if(i==300)rst=0;else if(i==302)rst=1;@(posedge clk_in);#1;samples=samples+1;
  if(clk_out!==rclk)errors=errors+1;@(negedge clk_in);end $finish;end
initial begin #15000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
