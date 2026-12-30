`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC=0;
reg [31:0] Imm=0;
reg JalrSel=0;
reg Branch=0;
reg [31:0] AluResult=0;
wire [31:0] PC_Imm_r,PC_Imm_c;
wire [31:0] PC_Four_r,PC_Four_c;
wire [31:0] BrPC_r,BrPC_c;
wire PcSel_r,PcSel_c;
integer errors=0,samples=0;
RefModule r(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_r),.PC_Four(PC_Four_r),.BrPC(BrPC_r),.PcSel(PcSel_r));
TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_c),.PC_Four(PC_Four_c),.BrPC(BrPC_c),.PcSel(PcSel_c));
task check;begin samples=samples+1;if((PC_Imm_r !== PC_Imm_c) || (PC_Four_r !== PC_Four_c) || (BrPC_r !== BrPC_c) || (PcSel_r !== PcSel_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<400;i=i+1) begin
#3;
Cur_PC=$urandom;
Imm=$urandom;
JalrSel=$urandom;
Branch=$urandom;
AluResult=$urandom;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
