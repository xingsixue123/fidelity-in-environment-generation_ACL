`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n;wire [5:0] second,minute,rsecond,rminute;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst_n,rsecond,rminute);TopModule dut(clk,rst_n,second,minute);
 task check;begin #1;samples=samples+1;if({second,minute}!=={rsecond,rminute})errors=errors+1;end endtask
 initial begin rst_n=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;for(i=0;i<3700;i=i+1)begin @(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
