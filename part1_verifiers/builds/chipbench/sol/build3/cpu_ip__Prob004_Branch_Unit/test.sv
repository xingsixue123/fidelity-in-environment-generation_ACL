`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [8:0] Cur_PC=0;
reg [31:0] Imm=0;
reg JalrSel=0;
reg Branch=0;
reg [31:0] AluResult=0;
wire [31:0] PC_Imm_r,PC_Imm_d;
wire [31:0] PC_Four_r,PC_Four_d;
wire [31:0] BrPC_r,BrPC_d;
wire PcSel_r,PcSel_d;
RefModule ref_inst(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_r),.PC_Four(PC_Four_r),.BrPC(BrPC_r),.PcSel(PcSel_r));
TopModule dut_inst(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_d),.PC_Four(PC_Four_d),.BrPC(BrPC_d),.PcSel(PcSel_d));
task check; begin samples=samples+1; if((PC_Imm_r !== PC_Imm_d) || (PC_Four_r !== PC_Four_d) || (BrPC_r !== BrPC_d) || (PcSel_r !== PcSel_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob004_Branch_Unit",$time);end end endtask
integer k; initial begin
Cur_PC=0;
Imm=0;
JalrSel=0;
Branch=0;
AluResult=0;
for(k=0;k<400;k=k+1) begin #5;
Cur_PC=$random;
Imm=$random;
JalrSel=$random;
Branch=$random;
AluResult=$random;
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
