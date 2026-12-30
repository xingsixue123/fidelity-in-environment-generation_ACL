`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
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
RefModule u_ref (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
TopModule u_dut (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));
task check; begin
samples=samples+1;
if ((ALUSrc_dut !== ALUSrc_ref) || (MemtoReg_dut !== MemtoReg_ref) || (RegWrite_dut !== RegWrite_ref) || (MemRead_dut !== MemRead_ref) || (MemWrite_dut !== MemWrite_ref) || (ALUOp_dut !== ALUOp_ref) || (Branch_dut !== Branch_ref) || (JalrSel_dut !== JalrSel_ref) || (RWSel_dut !== RWSel_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
Opcode=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
Opcode=(i%9==0)?7'b0110011:(i%9==1)?7'b0010011:(i%9==2)?7'b0000011:(i%9==3)?7'b0100011:(i%9==4)?7'b1100011:(i%9==5)?7'b1101111:(i%9==6)?7'b1100111:(i%9==7)?7'b0110111:7'b0010111;
#1; check();
end
#10; $finish;
end
endmodule
