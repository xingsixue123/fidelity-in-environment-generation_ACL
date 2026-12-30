`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg [8:0] Cur_PC;
reg [31:0] Imm;
reg JalrSel;
reg Branch;
reg [31:0] AluResult;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule u_ref (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
TopModule u_dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));
task check; begin
samples=samples+1;
if ((PC_Imm_dut !== PC_Imm_ref) || (PC_Four_dut !== PC_Four_ref) || (BrPC_dut !== BrPC_ref) || (PcSel_dut !== PcSel_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
Cur_PC=0;
Imm=0;
JalrSel=0;
Branch=0;
AluResult=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
Cur_PC=$urandom;
Imm=$urandom;
JalrSel=(i%13==0 || i%17==0 || ($urandom%4==0));
Branch=(i%13==0 || i%17==0 || ($urandom%4==0));
AluResult=$urandom;
#1; check();
end
#10; $finish;
end
endmodule
