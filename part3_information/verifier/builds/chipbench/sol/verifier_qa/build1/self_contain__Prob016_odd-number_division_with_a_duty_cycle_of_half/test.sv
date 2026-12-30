`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk_in;
reg rst;
wire clk_out7_ref, clk_out7_dut;
RefModule u_ref(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_ref));
TopModule u_dut(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(clk_out7_ref !== 1'bx && clk_out7_ref !== clk_out7_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk_in=1;#1;check;#4 clk_in=0;#1;check;end endtask
initial begin
clk_in=0;
rst=0;
step;step;
rst=1;
#1;check;
repeat(400) begin
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
