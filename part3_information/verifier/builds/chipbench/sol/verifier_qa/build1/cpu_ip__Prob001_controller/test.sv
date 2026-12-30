`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [6:0] Opcode;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [1:0] RWSel_ref, RWSel_dut;
RefModule u_ref(.Opcode(Opcode),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
TopModule u_dut(.Opcode(Opcode),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(ALUSrc_ref !== 1'bx && ALUSrc_ref !== ALUSrc_dut) bad=1;
if(1) if(MemtoReg_ref !== 1'bx && MemtoReg_ref !== MemtoReg_dut) bad=1;
if(1) if(RegWrite_ref !== 1'bx && RegWrite_ref !== RegWrite_dut) bad=1;
if(1) if(MemRead_ref !== 1'bx && MemRead_ref !== MemRead_dut) bad=1;
if(1) if(MemWrite_ref !== 1'bx && MemWrite_ref !== MemWrite_dut) bad=1;
if(1) for(j=0;j<2;j=j+1) if(ALUOp_ref[j] !== 1'bx && ALUOp_ref[j] !== ALUOp_dut[j]) bad=1;
if(1) if(Branch_ref !== 1'bx && Branch_ref !== Branch_dut) bad=1;
if(1) if(JalrSel_ref !== 1'bx && JalrSel_ref !== JalrSel_dut) bad=1;
if(1) for(j=0;j<2;j=j+1) if(RWSel_ref[j] !== 1'bx && RWSel_ref[j] !== RWSel_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
Opcode=0;
probe;
#1;check;
for(integer k=0;k<128;k=k+1) begin Opcode=k;probe;end
repeat(400) begin
Opcode=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
