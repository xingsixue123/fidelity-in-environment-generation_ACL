`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg data=0;
reg data_valid=0;
wire match_ref,match_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({match_dut} !== {match_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{match_ref},{match_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
for(i=0;i<256;i=i+1)for(j=7;j>=0;j=j-1)begin data=(i>>j)&1;data_valid=1;tick;if(j%3==0)begin data_valid=0;data=~data;tick;end end
 for(i=0;i<2000;i=i+1)begin data=rng();data_valid=(rng()%4!=0);tick;if(i%313==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
