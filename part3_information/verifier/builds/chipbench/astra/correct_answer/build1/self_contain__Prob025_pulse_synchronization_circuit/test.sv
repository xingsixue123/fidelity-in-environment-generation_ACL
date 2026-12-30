`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk_fast=0;
reg clk_slow=0;
reg rst_n=0;
reg data_in=0;
wire data_out_ref,data_out_dut;
RefModule oracle(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_ref));
TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({data_out_dut} !== {data_out_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{data_out_ref},{data_out_dut});end
 end end endtask

 always #5 clk_fast=~clk_fast;
 initial begin #3;forever #50 clk_slow=~clk_slow;end
 always @(clk_fast or clk_slow)begin #1;check;end
 task reset_all;begin data_in=0;#2;rst_n=0;#1;checking=1;check;#120;rst_n=1;#1;check;end endtask
 task pulse_reset;begin data_in=0;@(negedge clk_fast);#0.1;rst_n=0;#0.1;check;rst_n=1;#0.1;check;end endtask
 task pulse(input integer cycles);begin @(negedge clk_fast);#1;data_in=1;repeat(cycles)@(negedge clk_fast);#1;data_in=0;end endtask
 initial begin rst_n=1;#1;reset_all;
 for(i=0;i<80;i=i+1)begin #401;repeat(i%10)@(negedge clk_fast);pulse(1);if(i%17==0)begin #23;pulse_reset;end end
 // Even-length levels cancel source toggles; odd lengths produce one event
 // when all toggles fall between slow sampling edges.
 for(i=0;i<12;i=i+1)begin @(posedge clk_slow);#2;pulse(2+i%2);#500;end
 #400;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
