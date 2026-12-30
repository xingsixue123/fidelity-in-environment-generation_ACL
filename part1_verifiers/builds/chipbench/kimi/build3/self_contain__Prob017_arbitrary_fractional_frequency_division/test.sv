`timescale 1ps/1ps
module tb;
  logic clk_in=0,rst;wire clk_out,rclk_out;integer errors=0,samples=0,k;
  always #5 clk_in=~clk_in;RefModule refm(clk_in,rst,clk_out);TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out(rclk_out));
  always@(posedge clk_in or negedge rst)begin#1;samples=samples+1;if(clk_out!==rclk_out)errors=errors+1;end
  initial begin rst=0;#12;rst=1;for(k=0;k<2000;k=k+1)begin@(negedge clk_in);if(k%487==0)begin#1 rst=0;#2 rst=1;end end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
