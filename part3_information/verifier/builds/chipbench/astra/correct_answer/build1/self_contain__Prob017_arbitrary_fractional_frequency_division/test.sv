`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk_in=0;
reg rst=0;
wire clk_out_ref,clk_out_dut;
RefModule oracle(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_ref));
TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({clk_out_dut} !== {clk_out_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{clk_out_ref},{clk_out_dut});end
 end end endtask
task tick;begin #2;check;#3;clk_in=1;#1;check;#4;clk_in=0;#1;check;end endtask
 task reset_all;begin #2;rst=0;#1;checking=1;check;tick;tick;#2;rst=1;#1;check;end endtask
 task pulse_reset;begin #2;rst=0;#1;check;rst=1;#1;check;end endtask
initial begin
rst=1;#1;reset_all;
repeat(1740)tick;for(i=0;i<20;i=i+1)begin pulse_reset;repeat(17+i*11)tick;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
