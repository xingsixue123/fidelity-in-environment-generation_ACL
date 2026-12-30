`timescale 1ns/1ps
module tb;
logic [8:0] Cur_PC;
logic [31:0] Imm;
logic JalrSel;
logic Branch;
logic [31:0] AluResult;
logic [31:0] PC_Imm_ref;
logic [31:0] PC_Four_ref;
logic [31:0] BrPC_ref;
logic PcSel_ref;
logic [31:0] PC_Imm_dut;
logic [31:0] PC_Four_dut;
logic [31:0] BrPC_dut;
logic PcSel_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<32;k=k+1) if(PC_Imm_ref[k] !== 1'bx && PC_Imm_ref[k] !== PC_Imm_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(PC_Four_ref[k] !== 1'bx && PC_Four_ref[k] !== PC_Four_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(BrPC_ref[k] !== 1'bx && BrPC_ref[k] !== BrPC_dut[k]) bad=1;
if(PcSel_ref !== 1'bx && PcSel_ref !== PcSel_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

Cur_PC=0; Imm=0; JalrSel=0; Branch=0; AluResult=0;
for(integer i=0;i<300;i=i+1) begin
  @(negedge tick);
  Cur_PC=$urandom;
Imm=$urandom;
JalrSel=$urandom;
Branch=$urandom;
AluResult=$urandom;
  
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
