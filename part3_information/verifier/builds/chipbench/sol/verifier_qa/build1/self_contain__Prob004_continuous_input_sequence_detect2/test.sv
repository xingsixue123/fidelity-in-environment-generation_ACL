`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg data;
reg data_valid;
wire match_ref, match_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(match_ref !== 1'bx && match_ref !== match_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
data=0;
data_valid=0;
step;step;
rst_n=1;
#1;check;
data_valid=1;for(integer k=11;k>=0;k=k-1) begin data=(12'b011001100110>>k)&1;step;end data_valid=0;repeat(3) step;
repeat(400) begin
data=$urandom;
data_valid=$urandom;
step;end
rst_n=0;#1;check;step;rst_n=1;repeat(40) step;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
