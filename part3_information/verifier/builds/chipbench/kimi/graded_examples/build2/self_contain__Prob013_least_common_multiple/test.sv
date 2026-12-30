`timescale 1ns/1ps
module tb;reg clk=0,rst_n,vld_in;reg[7:0]A,B;wire[15:0]lcm_out,rlcm;wire[7:0]mcd_out,rmcd;wire vld_out,rvalid;integer errors=0,samples=0,i,cycles;always #5 clk=~clk;
TopModule dut(clk,rst_n,A,B,vld_in,lcm_out,mcd_out,vld_out);RefModule refm(clk,rst_n,A,B,vld_in,rlcm,rmcd,rvalid);
task check;begin #1;samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm,rmcd,rvalid})errors=errors+1;end endtask
task operate(input[7:0]aa,bb);begin @(negedge clk);A=aa;B=bb;vld_in=1;@(posedge clk);check;@(negedge clk);vld_in=0;
 cycles=0;while(!rvalid&&cycles<600)begin @(posedge clk);check;cycles=cycles+1;end @(posedge clk);check;end endtask
initial begin rst_n=0;A=0;B=0;vld_in=0;@(negedge clk);#1;check;rst_n=1;operate(12,18);operate(7,13);operate(0,9);operate(0,0);operate(255,255);
 for(i=0;i<20;i=i+1)operate(1+($urandom%80),1+($urandom%80));$finish;end
initial begin #200000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
