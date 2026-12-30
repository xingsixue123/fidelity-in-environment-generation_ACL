`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
wire [5:0] second_ref,second_dut;
wire [5:0] minute_ref,minute_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.second(second_ref),.minute(minute_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.second(second_dut),.minute(minute_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({second_dut,minute_dut} !== {second_ref,minute_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{second_ref,minute_ref},{second_dut,minute_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
repeat(3750)tick;pulse_reset;repeat(125)tick;reset_all;repeat(3700)tick;
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
