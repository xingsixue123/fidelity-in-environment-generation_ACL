`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [3:0] A_in;
reg [3:0] B_in;
reg C_1;
wire [3:0] S_ref, S_dut;
wire CO_ref, CO_dut;
RefModule u_ref(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule u_dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<4;j=j+1) if(S_ref[j] !== 1'bx && S_ref[j] !== S_dut[j]) bad=1;
if(1) if(CO_ref !== 1'bx && CO_ref !== CO_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
A_in=0;
B_in=0;
C_1=0;
probe;
#1;check;
repeat(400) begin
A_in=$urandom;
B_in=$urandom;
C_1=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
