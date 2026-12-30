`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg data;
wire match_ref, match_dut;
wire not_match_ref, not_match_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.data(data),.match(match_ref),.not_match(not_match_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.data(data),.match(match_dut),.not_match(not_match_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(match_ref !== 1'bx && match_ref !== match_dut) bad=1;
if(1) if(not_match_ref !== 1'bx && not_match_ref !== not_match_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
data=0;
step;step;
rst_n=1;
#1;check;
repeat(400) begin
data=$urandom;
step;end
rst_n=0;#1;check;step;rst_n=1;repeat(40) step;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
