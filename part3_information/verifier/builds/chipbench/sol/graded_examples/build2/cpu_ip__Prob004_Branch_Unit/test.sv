`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [8:0] Cur_PC=0;
reg [31:0] Imm=0;
reg JalrSel=0;
reg Branch=0;
reg [31:0] AluResult=0;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule good(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
TopModule dut(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (PC_Imm_ref[bitidx] !== 1'bx && PC_Imm_dut[bitidx] !== PC_Imm_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (PC_Four_ref[bitidx] !== 1'bx && PC_Four_dut[bitidx] !== PC_Four_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (BrPC_ref[bitidx] !== 1'bx && BrPC_dut[bitidx] !== BrPC_ref[bitidx]) errors=errors+1;
if (PcSel_ref !== 1'bx && PcSel_dut !== PcSel_ref) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<250;step=step+1) begin
#3;
Cur_PC=$urandom; Imm=$urandom; JalrSel=step[0]; Branch=step[1]; AluResult=step[2] ? $urandom|1 : $urandom&~1;
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
