`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC = '0;
reg [31:0] Imm = '0;
reg JalrSel = '0;
reg Branch = '0;
reg [31:0] AluResult = '0;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
TopModule  dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (PC_Imm_dut !== PC_Imm_ref) bad=1;
if (PC_Four_dut !== PC_Four_ref) bad=1;
if (BrPC_dut !== BrPC_ref) bad=1;
if (PcSel_dut !== PcSel_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask



initial begin
 
 checking=1;
 for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
Cur_PC=i; {JalrSel,Branch}=j>>1; AluResult=(rnd()&32'hfffffffe)|(j&1);
Imm=(i%3==0)?32'hffffffff:(i%3==1)?32'h80000000:rnd(); #2; check;
end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
