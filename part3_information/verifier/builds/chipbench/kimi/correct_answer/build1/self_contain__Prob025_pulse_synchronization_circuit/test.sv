`timescale 1ns/1ps
module tb;
 reg clk_fast=0,clk_slow=0,rst_n=0,data_in=0;
 wire data_out_ref,data_out_dut;
 integer errors=0,samples=0,i;
 always #1 clk_fast=~clk_fast;
 always #10 clk_slow=~clk_slow;
 RefModule ref_i(.clk_fast,.clk_slow,.rst_n,.data_in,.data_out(data_out_ref));
 TopModule dut_i(.clk_fast,.clk_slow,.rst_n,.data_in,.data_out(data_out_dut));
 task check;begin #0.1;samples=samples+1;if(data_out_ref!==data_out_dut)errors=errors+1;end endtask
 always @(posedge clk_fast or posedge clk_slow or negedge rst_n)check;
 initial begin
  #0.2;check;#3;rst_n=1;
  // One-cycle pulses, held levels, and pulses at different slow-clock phases.
  for(i=0;i<12;i=i+1)begin
   repeat(12)@(negedge clk_fast);data_in=1;
   repeat(1+(i%3))@(negedge clk_fast);data_in=0;
  end
  repeat(20)@(negedge clk_fast);rst_n=0;#0.2;check;#2;rst_n=1;
  repeat(8)@(negedge clk_fast);data_in=1;@(negedge clk_fast);data_in=0;
  repeat(80)@(negedge clk_fast);$finish;
 end
 initial begin #30000;$display("TIMEOUT");$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
