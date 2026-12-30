`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg mode=0;
wire [3:0] number_ref,number_dut;
wire zero_ref,zero_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_ref),.zero(zero_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_dut),.zero(zero_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({number_dut,zero_dut} !== {number_ref,zero_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{number_ref,zero_ref},{number_dut,zero_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
mode=1;repeat(50)tick;mode=0;repeat(50)tick;
 for(i=0;i<1200;i=i+1)begin mode=rng();tick;if(i%149==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
