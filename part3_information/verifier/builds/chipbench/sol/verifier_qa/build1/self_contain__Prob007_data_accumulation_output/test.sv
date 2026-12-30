`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg [7:0] data_in;
reg valid_a;
reg ready_b;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_out(data_out_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_out(data_out_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(ready_a_ref !== 1'bx && ready_a_ref !== ready_a_dut) bad=1;
if(1) if(valid_b_ref !== 1'bx && valid_b_ref !== valid_b_dut) bad=1;
if(1) for(j=0;j<10;j=j+1) if(data_out_ref[j] !== 1'bx && data_out_ref[j] !== data_out_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
data_in=0;
valid_a=0;
ready_b=0;
step;step;
rst_n=1;
#1;check;
repeat(400) begin
data_in=$urandom;
valid_a=$urandom;
ready_b=$urandom;
step;end
rst_n=0;#1;check;step;rst_n=1;repeat(40) step;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
