`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg pass_request=0;
wire [7:0] clock_ref,clock_dut;
wire red_ref,red_dut;
wire yellow_ref,yellow_dut;
wire green_ref,green_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({clock_dut,red_dut,yellow_dut,green_dut} !== {clock_ref,red_ref,yellow_ref,green_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{clock_ref,red_ref,yellow_ref,green_ref},{clock_dut,red_dut,yellow_dut,green_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
pass_request=0;repeat(400)tick;
 for(i=0;i<2200;i=i+1)begin pass_request=(i%101<10)||(rng()%11==0);tick;if(i%701==0)pulse_reset;end
 pass_request=1;repeat(150)tick;
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
