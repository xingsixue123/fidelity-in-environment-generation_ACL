`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [31:0] SrcA;
reg [31:0] SrcB;
reg [3:0] Operation;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule u_ref(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule u_dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<32;j=j+1) if(ALUResult_ref[j] !== 1'bx && ALUResult_ref[j] !== ALUResult_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
SrcA=0;
SrcB=0;
Operation=0;
probe;
#1;check;
repeat(400) begin
SrcA=$urandom;
SrcB=$urandom;
Operation=$urandom_range(0,14);if(Operation==11)Operation=15;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
