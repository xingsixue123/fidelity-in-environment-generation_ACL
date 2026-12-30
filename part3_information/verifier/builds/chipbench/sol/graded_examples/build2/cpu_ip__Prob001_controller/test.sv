`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [6:0] Opcode=0;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [1:0] RWSel_ref, RWSel_dut;
RefModule good(.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
TopModule dut(.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));
task check; begin
samples=samples+1;
if (ALUSrc_ref !== 1'bx && ALUSrc_dut !== ALUSrc_ref) errors=errors+1;
if (MemtoReg_ref !== 1'bx && MemtoReg_dut !== MemtoReg_ref) errors=errors+1;
if (RegWrite_ref !== 1'bx && RegWrite_dut !== RegWrite_ref) errors=errors+1;
if (MemRead_ref !== 1'bx && MemRead_dut !== MemRead_ref) errors=errors+1;
if (MemWrite_ref !== 1'bx && MemWrite_dut !== MemWrite_ref) errors=errors+1;
for(integer bitidx=0; bitidx<2; bitidx=bitidx+1) if (ALUOp_ref[bitidx] !== 1'bx && ALUOp_dut[bitidx] !== ALUOp_ref[bitidx]) errors=errors+1;
if (Branch_ref !== 1'bx && Branch_dut !== Branch_ref) errors=errors+1;
if (JalrSel_ref !== 1'bx && JalrSel_dut !== JalrSel_ref) errors=errors+1;
for(integer bitidx=0; bitidx<2; bitidx=bitidx+1) if (RWSel_ref[bitidx] !== 1'bx && RWSel_dut[bitidx] !== RWSel_ref[bitidx]) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<360;step=step+1) begin
#3;
case (step % 11) 0:Opcode=7'h03; 1:Opcode=7'h23; 2:Opcode=7'h33; 3:Opcode=7'h13; 4:Opcode=7'h63; 5:Opcode=7'h6f; 6:Opcode=7'h67; 7:Opcode=7'h37; 8:Opcode=7'h17; default:Opcode=$urandom; endcase
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
