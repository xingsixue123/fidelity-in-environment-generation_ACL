`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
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
RefModule good(.Opcode(Opcode),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
TopModule dut(.Opcode(Opcode),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));
task check; begin samples=samples+1;
if (ALUSrc_ref!==1'bx && ALUSrc_ref !== ALUSrc_dut) errors=errors+1;
if (MemtoReg_ref!==1'bx && MemtoReg_ref !== MemtoReg_dut) errors=errors+1;
if (RegWrite_ref!==1'bx && RegWrite_ref !== RegWrite_dut) errors=errors+1;
if (MemRead_ref!==1'bx && MemRead_ref !== MemRead_dut) errors=errors+1;
if (MemWrite_ref!==1'bx && MemWrite_ref !== MemWrite_dut) errors=errors+1;
for(j=0;j<2;j=j+1) if(ALUOp_ref[j]!==1'bx && ALUOp_ref[j]!==ALUOp_dut[j]) errors=errors+1;
if (Branch_ref!==1'bx && Branch_ref !== Branch_dut) errors=errors+1;
if (JalrSel_ref!==1'bx && JalrSel_ref !== JalrSel_dut) errors=errors+1;
for(j=0;j<2;j=j+1) if(RWSel_ref[j]!==1'bx && RWSel_ref[j]!==RWSel_dut[j]) errors=errors+1;
end endtask
initial begin
Opcode=0;
for(i=0;i<1000;i=i+1) begin #5;
Opcode=(i<9? (i==0?7'h03:i==1?7'h23:i==2?7'h33:i==3?7'h13:i==4?7'h63:i==5?7'h6f:i==6?7'h67:i==7?7'h37:7'h17):$urandom);
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
