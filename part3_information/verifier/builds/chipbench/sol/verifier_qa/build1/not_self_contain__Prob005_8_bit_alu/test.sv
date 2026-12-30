`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [7:0] in_A;
reg [7:0] in_B;
reg [1:0] in_operation;
wire [7:0] out_c_ref, out_c_dut;
RefModule u_ref(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule u_dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<8;j=j+1) if(out_c_ref[j] !== 1'bx && out_c_ref[j] !== out_c_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
in_A=0;
in_B=0;
in_operation=0;
probe;
#1;check;
repeat(400) begin
in_A=$urandom;
in_B=$urandom;
in_operation=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
