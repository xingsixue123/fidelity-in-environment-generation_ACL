`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg set;
reg [3:0] set_num;
wire zero_ref, zero_dut;
wire [3:0] number_ref, number_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_ref),.number(number_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_dut),.number(number_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(zero_ref !== 1'bx && zero_ref !== zero_dut) bad=1;
if(1) for(j=0;j<4;j=j+1) if(number_ref[j] !== 1'bx && number_ref[j] !== number_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
set=0;
set_num=0;
step;step;
rst_n=1;
#1;check;
repeat(400) begin
set=$urandom;
set_num=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
