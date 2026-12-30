`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg A;
reg B;
reg Ci;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule u_ref(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule u_dut(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(D_ref !== 1'bx && D_ref !== D_dut) bad=1;
if(1) if(Co_ref !== 1'bx && Co_ref !== Co_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
A=0;
B=0;
Ci=0;
probe;
#1;check;
for(integer k=0;k<8;k=k+1) begin {A,B,Ci}=k;probe;end
repeat(400) begin
A=$urandom;
B=$urandom;
Ci=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
