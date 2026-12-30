`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg [3:0] mul_a=0;
reg [3:0] mul_b=0;
wire [7:0] mul_out_ref,mul_out_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({mul_out_dut} !== {mul_out_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{mul_out_ref},{mul_out_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
for(i=0;i<256;i=i+1)begin {mul_a,mul_b}=i;tick;end repeat(3)tick;
 for(i=0;i<1000;i=i+1)begin mul_a=rng();mul_b=rng();tick;if(i%79==0)pulse_reset;end repeat(3)tick;
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
