`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst;
reg data;
wire flag_ref, flag_dut;
RefModule u_ref(.clk(clk),.rst(rst),.data(data),.flag(flag_ref));
TopModule u_dut(.clk(clk),.rst(rst),.data(data),.flag(flag_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(flag_ref !== 1'bx && flag_ref !== flag_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst=0;
data=0;
step;step;
rst=1;
#1;check;
repeat(400) begin
data=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
