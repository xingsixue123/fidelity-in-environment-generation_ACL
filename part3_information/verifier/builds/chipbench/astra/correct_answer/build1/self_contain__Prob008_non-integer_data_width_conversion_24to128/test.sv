`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg valid_in=0;
reg [23:0] data_in=0;
wire valid_out_ref,valid_out_dut;
wire [127:0] data_out_ref,data_out_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_ref),.data_out(data_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_dut),.data_out(data_out_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({valid_out_dut,data_out_dut} !== {valid_out_ref,data_out_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{valid_out_ref,data_out_ref},{valid_out_dut,data_out_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
valid_in=1;for(i=0;i<192;i=i+1)begin data_in=i*'h10203+'h81;tick;end
 for(i=0;i<1800;i=i+1)begin valid_in=(rng()%4!=0);data_in=rng();tick;if(i%137==0)pulse_reset;end
 valid_in=0;repeat(10)tick;
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
