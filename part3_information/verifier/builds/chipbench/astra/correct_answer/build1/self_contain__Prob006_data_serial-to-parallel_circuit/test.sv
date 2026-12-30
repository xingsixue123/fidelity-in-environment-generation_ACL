`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg valid_a=0;
reg data_a=0;
wire ready_a_ref,ready_a_dut;
wire valid_b_ref,valid_b_dut;
wire [5:0] data_b_ref,data_b_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_b(data_b_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_b(data_b_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({ready_a_dut,valid_b_dut,data_b_dut} !== {ready_a_ref,valid_b_ref,data_b_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{ready_a_ref,valid_b_ref,data_b_ref},{ready_a_dut,valid_b_dut,data_b_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
valid_a=1;data_a=1;reset_all;tick;
 for(i=0;i<64;i=i+1)for(j=0;j<6;j=j+1)begin data_a=(i>>j)&1;valid_a=1;tick;end
 for(i=0;i<1600;i=i+1)begin valid_a=(rng()%3!=0);data_a=rng();tick;if(i%101==0)pulse_reset;end
 valid_a=0;repeat(10)tick;
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
