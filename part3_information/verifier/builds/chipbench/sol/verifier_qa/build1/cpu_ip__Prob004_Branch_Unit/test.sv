`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [8:0] Cur_PC;
reg [31:0] Imm;
reg JalrSel;
reg Branch;
reg [31:0] AluResult;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule u_ref(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule u_dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<32;j=j+1) if(PC_Imm_ref[j] !== 1'bx && PC_Imm_ref[j] !== PC_Imm_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(PC_Four_ref[j] !== 1'bx && PC_Four_ref[j] !== PC_Four_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(BrPC_ref[j] !== 1'bx && BrPC_ref[j] !== BrPC_dut[j]) bad=1;
if(1) if(PcSel_ref !== 1'bx && PcSel_ref !== PcSel_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
Cur_PC=0;
Imm=0;
JalrSel=0;
Branch=0;
AluResult=0;
probe;
#1;check;
repeat(400) begin
Cur_PC=$urandom;
Imm=$urandom;
JalrSel=$urandom;
Branch=$urandom;
AluResult=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
