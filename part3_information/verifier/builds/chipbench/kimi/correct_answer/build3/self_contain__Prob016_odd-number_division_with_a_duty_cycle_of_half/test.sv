`timescale 1ns/1ps
module tb;
  reg clk_in=0;always #5 clk_in=~clk_in;reg rst;wire clk_out7,rclk_out7;integer errors=0,samples=0,i;
  RefModule refdut(.clk_in(clk_in),.rst(rst),.clk_out7(rclk_out7));TopModule dut(.*);
  task edgecheck;begin @(clk_in);#1;samples=samples+1;if(clk_out7!==rclk_out7)errors=errors+1;end endtask
  initial begin rst=0;#1;samples=samples+1;if(clk_out7!==rclk_out7)errors=errors+1;for(i=0;i<4;i=i+1)edgecheck;rst=1;for(i=0;i<100;i=i+1)begin if(i==43)rst=0;if(i==46)rst=1;edgecheck;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
