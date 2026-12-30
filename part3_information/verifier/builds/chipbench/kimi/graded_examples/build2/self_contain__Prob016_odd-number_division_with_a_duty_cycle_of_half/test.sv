`timescale 1ns/1ps
module tb;reg clk_in=0,rst;wire clk_out7,rclk;integer errors=0,samples=0,i;always #5 clk_in=~clk_in;
TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7));RefModule refm(clk_in,rst,rclk);
task check;begin #1;samples=samples+1;if(clk_out7!==rclk)errors=errors+1;end endtask
initial begin rst=0;@(negedge clk_in);check;rst=1;for(i=0;i<160;i=i+1)begin if(i%47==0)rst=0;else rst=1;
 @(posedge clk_in);check;@(negedge clk_in);check;end $finish;end
initial begin #5000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
