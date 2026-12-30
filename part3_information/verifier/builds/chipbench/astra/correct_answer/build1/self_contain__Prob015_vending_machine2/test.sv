`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst=0;
reg d1=0;
reg d2=0;
reg sel=0;
wire out1_ref,out1_dut;
wire out2_ref,out2_dut;
wire out3_ref,out3_dut;
RefModule oracle(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({out1_dut,out2_dut,out3_dut} !== {out1_ref,out2_ref,out3_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{out1_ref,out2_ref,out3_ref},{out1_dut,out2_dut,out3_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst=0;#1;checking=1;check;tick;tick;#2;rst=1;#1;check;end endtask
 task pulse_reset;begin #2;rst=0;#1;check;rst=1;#1;check;end endtask
initial begin
rst=1;#1;reset_all;
for(i=0;i<256;i=i+1)begin sel=i&1;d1=(i>>1)&1;d2=(i>>2)&1;tick;end
 for(i=0;i<1600;i=i+1)begin {sel,d1,d2}=rng();tick;if(i%173==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
