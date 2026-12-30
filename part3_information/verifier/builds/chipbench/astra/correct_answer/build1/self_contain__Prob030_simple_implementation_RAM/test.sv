`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg read_en=0;
reg write_en=0;
reg [7:0] read_addr=0;
reg [7:0] write_addr=0;
reg [3:0] write_data=0;
wire [3:0] read_data_ref,read_data_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({read_data_dut} !== {read_data_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{read_data_ref},{read_data_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
read_en=1;write_en=0;for(i=0;i<8;i=i+1)begin read_addr=i;tick;end
 for(j=0;j<16;j=j+1)begin write_en=1;read_en=0;write_data=j;for(i=0;i<8;i=i+1)begin write_addr=i;write_data=j^i;tick;end
 write_en=0;read_en=1;for(i=0;i<8;i=i+1)begin read_addr=i;tick;end end
 for(i=0;i<1800;i=i+1)begin read_addr=rng()%8;write_addr=(read_addr+1+rng()%7)%8;read_en=rng();write_en=rng();write_data=rng();tick;if(i%179==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
