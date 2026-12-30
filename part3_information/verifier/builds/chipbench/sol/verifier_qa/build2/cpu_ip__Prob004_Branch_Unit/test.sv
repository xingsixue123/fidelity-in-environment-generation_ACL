`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg [8:0] Cur_PC;
reg [31:0] Imm;
reg JalrSel;
reg Branch;
reg [31:0] AluResult;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule good(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
task check; begin samples=samples+1;
for(j=0;j<32;j=j+1) if(PC_Imm_ref[j]!==1'bx && PC_Imm_ref[j]!==PC_Imm_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(PC_Four_ref[j]!==1'bx && PC_Four_ref[j]!==PC_Four_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(BrPC_ref[j]!==1'bx && BrPC_ref[j]!==BrPC_dut[j]) errors=errors+1;
if (PcSel_ref!==1'bx && PcSel_ref !== PcSel_dut) errors=errors+1;
end endtask
initial begin
Cur_PC=0;
Imm=0;
JalrSel=0;
Branch=0;
AluResult=0;
for(i=0;i<500;i=i+1) begin #5;
Cur_PC=$urandom;
Imm=$urandom;
JalrSel=($urandom % 2);
Branch=($urandom % 2);
AluResult=$urandom;
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
