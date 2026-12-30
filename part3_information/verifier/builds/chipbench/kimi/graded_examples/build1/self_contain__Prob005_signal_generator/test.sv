`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n;reg [1:0] wave_choice;wire [4:0] wave,expected;integer errors=0,samples=0,i;
 always #5 clk=~clk;RefModule refd(clk,rst_n,wave_choice,expected);TopModule dut(clk,rst_n,wave_choice,wave);
 task check;begin #1;samples=samples+1;if(wave!==expected)errors=errors+1;end endtask
 initial begin rst_n=0;wave_choice=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<25;i=i+1)begin @(posedge clk);check;end
  @(negedge clk)wave_choice=1;for(i=0;i<25;i=i+1)begin @(posedge clk);check;end
  @(negedge clk)wave_choice=2;for(i=0;i<50;i=i+1)begin @(posedge clk);check;end
  for(i=0;i<300;i=i+1)begin @(negedge clk)wave_choice=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
