`timescale 1ps/1ps
module tb;
  logic clk_in=0,rst;wire clk_out7,rclk_out7;integer errors=0,samples=0,k;
  always #5 clk_in=~clk_in;RefModule refm(clk_in,rst,clk_out7);TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out7(rclk_out7));
  always@(clk_in or negedge rst)begin#1;samples=samples+1;if(clk_out7!==rclk_out7)errors=errors+1;end
  initial begin rst=0;#13;rst=1;for(k=0;k<300;k=k+1)begin@(negedge clk_in);if(k%97==0)begin#1 rst=0;#2 rst=1;end end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
