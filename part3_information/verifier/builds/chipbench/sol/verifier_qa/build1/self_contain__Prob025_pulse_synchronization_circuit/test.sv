`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk_fast;
reg clk_slow;
reg rst_n;
reg data_in;
wire data_out_ref, data_out_dut;
RefModule u_ref(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_ref));
TopModule u_dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(data_out_ref !== 1'bx && data_out_ref !== data_out_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; integer h;begin for(h=0;h<10;h=h+1) begin #2 clk_fast=1;#1;check;#2 clk_fast=0;end #2 clk_slow=1;#1;check;#2 clk_slow=0;#1;check;end endtask
initial begin
clk_fast=0;
clk_slow=0;
rst_n=0;
data_in=0;
step;step;
rst_n=1;
#1;check;
repeat(4) begin data_in=1;#2 clk_fast=1;#1;check;#2 clk_fast=0;data_in=0;repeat(4) step;end
repeat(400) begin
data_in=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
