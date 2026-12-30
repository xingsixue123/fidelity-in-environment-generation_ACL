`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg valid_in;
reg [23:0] data_in;
wire valid_out_ref, valid_out_dut;
wire [127:0] data_out_ref, data_out_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_ref),.data_out(data_out_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_dut),.data_out(data_out_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(valid_out_ref !== 1'bx && valid_out_ref !== valid_out_dut) bad=1;
if(1) for(j=0;j<128;j=j+1) if(data_out_ref[j] !== 1'bx && data_out_ref[j] !== data_out_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
valid_in=0;
data_in=0;
step;step;
rst_n=1;
#1;check;
valid_in=1;repeat(32) begin data_in=$urandom;step;end
repeat(400) begin
valid_in=$urandom;
data_in=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
