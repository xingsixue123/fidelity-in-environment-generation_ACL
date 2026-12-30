`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
wire [5:0] second_ref, second_dut;
wire [5:0] minute_ref, minute_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.second(second_ref),.minute(minute_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.second(second_dut),.minute(minute_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<6;j=j+1) if(second_ref[j] !== 1'bx && second_ref[j] !== second_dut[j]) bad=1;
if(1) for(j=0;j<6;j=j+1) if(minute_ref[j] !== 1'bx && minute_ref[j] !== minute_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
step;step;
rst_n=1;
#1;check;
repeat(3665) step;
repeat(400) begin
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
