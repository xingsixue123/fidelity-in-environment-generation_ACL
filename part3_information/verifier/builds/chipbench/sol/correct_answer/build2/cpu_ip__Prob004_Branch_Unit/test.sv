`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC;
reg [31:0] Imm;
reg  JalrSel;
reg  Branch;
reg [31:0] AluResult;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire  PcSel_ref, PcSel_dut;
RefModule ref_i(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule dut_i(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (PC_Imm_dut !== PC_Imm_ref) begin errors=errors+1; if (errors<8) $display("Mismatch PC_Imm at %0t: ref=%h dut=%h",$time,PC_Imm_ref,PC_Imm_dut); end
if (PC_Four_dut !== PC_Four_ref) begin errors=errors+1; if (errors<8) $display("Mismatch PC_Four at %0t: ref=%h dut=%h",$time,PC_Four_ref,PC_Four_dut); end
if (BrPC_dut !== BrPC_ref) begin errors=errors+1; if (errors<8) $display("Mismatch BrPC at %0t: ref=%h dut=%h",$time,BrPC_ref,BrPC_dut); end
if (PcSel_dut !== PcSel_ref) begin errors=errors+1; if (errors<8) $display("Mismatch PcSel at %0t: ref=%h dut=%h",$time,PcSel_ref,PcSel_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
Cur_PC=0;
Imm=0;
JalrSel=0;
Branch=0;
AluResult=0;
for(k=0;k<600;k=k+1) begin
Cur_PC=$urandom;
Imm=$urandom;
JalrSel=$urandom;
Branch=$urandom;
AluResult=$urandom;
#2; check(); end $finish; end
endmodule
