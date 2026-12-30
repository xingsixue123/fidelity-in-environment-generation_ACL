`timescale 1ns/1ps
module tb;
 reg clk_in=0;always #5 clk_in=~clk_in;reg rst=0;wire clk_out7,rclk_out7;integer errors=0,samples=0,i;
 RefModule refm(.clk_in(clk_in),.rst(rst),.clk_out7(rclk_out7));TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7));
 always @(clk_in)begin#1;samples=samples+1;if(clk_out7!==rclk_out7)errors=errors+1;end
 initial begin repeat(3)@(posedge clk_in);#2 rst=1;for(i=0;i<300;i=i+1)begin@(posedge clk_in);if(i==111)#2 rst=0;if(i==113)#2 rst=1;end repeat(3)@(posedge clk_in);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#10000;$display("TIMEOUT");$finish;end
endmodule
