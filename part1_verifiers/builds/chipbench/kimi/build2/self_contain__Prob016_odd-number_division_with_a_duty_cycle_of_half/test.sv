`timescale 1ns/1ps
module tb;logic clk_in=0;always #5 clk_in=~clk_in;logic rst;wire clk_out7,rclk_out7;integer errors=0,samples=0;
    RefModule refm(.*,.clk_out7(rclk_out7));TopModule dut(.*);
    initial begin rst=0;#2;@(negedge clk_in);rst=1;repeat(100)@(negedge clk_in);#1 rst=0;#2;@(negedge clk_in);rst=1;repeat(50)@(negedge clk_in);$finish;end
    always @(posedge clk_in or negedge clk_in)begin #1;samples=samples+1;if(clk_out7!==rclk_out7)errors=errors+1;end
    always @(negedge rst)begin #1;samples=samples+1;if(clk_out7!==rclk_out7)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
