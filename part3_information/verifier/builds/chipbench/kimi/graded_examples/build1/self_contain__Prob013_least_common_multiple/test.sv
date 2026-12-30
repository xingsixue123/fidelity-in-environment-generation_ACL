`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,vld_in;reg [7:0] A,B;wire [15:0] lcm_out,rlcm_out;wire [7:0] mcd_out,rmcd_out;wire vld_out,rvld_out;
 integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst_n,A,B,vld_in,rlcm_out,rmcd_out,rvld_out);TopModule dut(clk,rst_n,A,B,vld_in,lcm_out,mcd_out,vld_out);
 task check;begin #1;samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm_out,rmcd_out,rvld_out})errors=errors+1;end endtask
 task run(input [7:0] x,input [7:0] y);begin @(negedge clk)A=x;B=y;vld_in=1;@(posedge clk);check;@(negedge clk)vld_in=0;while(!rvld_out)begin @(posedge clk);check;end @(posedge clk);check;end endtask
 initial begin rst_n=0;vld_in=0;A=0;B=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  run(12,18);run(7,13);run(255,255);run(0,9);run(9,0);run(0,0);for(i=0;i<12;i=i+1)run($urandom_range(1,40),$urandom_range(1,40));
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
