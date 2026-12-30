`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg valid_a;
reg data_a;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [5:0] data_b_ref, data_b_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_b(data_b_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_b(data_b_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(ready_a_ref !== 1'bx && ready_a_ref !== ready_a_dut) bad=1;
if(1) if(valid_b_ref !== 1'bx && valid_b_ref !== valid_b_dut) bad=1;
if(1) for(j=0;j<6;j=j+1) if(data_b_ref[j] !== 1'bx && data_b_ref[j] !== data_b_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
valid_a=0;
data_a=0;
step;step;
rst_n=1;
#1;check;
repeat(400) begin
valid_a=$urandom;
data_a=$urandom;
step;end
rst_n=0;#1;check;step;rst_n=1;repeat(40) step;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
