`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst;
reg d1;
reg d2;
reg sel;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
RefModule u_ref(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule u_dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(out1_ref !== 1'bx && out1_ref !== out1_dut) bad=1;
if(1) if(out2_ref !== 1'bx && out2_ref !== out2_dut) bad=1;
if(1) if(out3_ref !== 1'bx && out3_ref !== out3_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst=0;
d1=0;
d2=0;
sel=0;
step;step;
rst=1;
#1;check;
repeat(400) begin
d1=$urandom;
d2=$urandom;
sel=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
