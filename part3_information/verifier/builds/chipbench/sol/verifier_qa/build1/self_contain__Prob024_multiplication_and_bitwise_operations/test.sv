`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [7:0] A;
wire [15:0] B_ref, B_dut;
RefModule u_ref(.A(A),.B(B_ref));
TopModule u_dut(.A(A),.B(B_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<16;j=j+1) if(B_ref[j] !== 1'bx && B_ref[j] !== B_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
A=0;
probe;
#1;check;
repeat(400) begin
A=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
