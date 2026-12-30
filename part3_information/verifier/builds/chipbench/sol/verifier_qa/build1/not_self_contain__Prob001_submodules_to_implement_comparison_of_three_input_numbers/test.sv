`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg [7:0] a;
reg [7:0] b;
reg [7:0] c;
wire [7:0] d_ref, d_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<8;j=j+1) if(d_ref[j] !== 1'bx && d_ref[j] !== d_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
a=0;
b=0;
c=0;
step;step;
rst_n=1;
#1;check;
repeat(400) begin
a=$urandom;
b=$urandom;
c=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
