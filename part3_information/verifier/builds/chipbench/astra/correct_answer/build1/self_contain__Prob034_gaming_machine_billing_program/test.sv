`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg [9:0] money=0;
reg set=0;
reg boost=0;
wire [9:0] remain_ref,remain_dut;
wire yellow_ref,yellow_dut;
wire red_ref,red_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_ref),.yellow(yellow_ref),.red(red_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_dut),.yellow(yellow_dut),.red(red_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({remain_dut,yellow_dut,red_dut} !== {remain_ref,yellow_ref,red_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{remain_ref,yellow_ref,red_ref},{remain_dut,yellow_dut,red_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
for(i=0;i<24;i=i+1)begin reset_all;money=i;set=1;boost=i%2;tick;set=0;repeat(28)tick;end
 for(i=0;i<2000;i=i+1)begin money=rng();set=(rng()%7==0);boost=rng();tick;if(i%211==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
