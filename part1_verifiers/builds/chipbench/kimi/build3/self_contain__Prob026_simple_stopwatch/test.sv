`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n;wire[5:0]second,minute,rsecond,rminute;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,second,minute);TopModule dut(.clk(clk),.rst_n(rst_n),.second(rsecond),.minute(rminute));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({second,minute}!=={rsecond,rminute})errors=errors+1;end
  initial begin rst_n=0;@(negedge clk);rst_n=1;repeat(3700)@(negedge clk);rst_n=0;#2;rst_n=1;repeat(130)@(negedge clk);$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
