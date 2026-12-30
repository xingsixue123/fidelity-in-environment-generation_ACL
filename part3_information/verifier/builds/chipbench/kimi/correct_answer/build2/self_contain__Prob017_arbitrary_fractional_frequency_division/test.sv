`timescale 1ns/1ps
module tb;
 reg clk_in=0;always #5 clk_in=~clk_in;reg rst=0;wire clk_out,rclk_out;integer errors=0,samples=0,i;
 RefModule refm(.clk_in(clk_in),.rst(rst),.clk_out(rclk_out));TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out(clk_out));
 always @(negedge clk_in)begin samples=samples+1;if(clk_out!==rclk_out)errors=errors+1;end
 initial begin repeat(2)@(posedge clk_in);@(posedge clk_in);rst<=1;for(i=0;i<1000;i=i+1)begin@(posedge clk_in);if(i==444)rst<=0;if(i==446)rst<=1;end repeat(3)@(posedge clk_in);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#20000;$display("TIMEOUT");$finish;end
endmodule
