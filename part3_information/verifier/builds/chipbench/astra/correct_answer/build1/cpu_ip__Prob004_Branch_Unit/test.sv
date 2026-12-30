`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg [8:0] Cur_PC=0;
reg [31:0] Imm=0;
reg JalrSel=0;
reg Branch=0;
reg [31:0] AluResult=0;
wire [31:0] PC_Imm_ref,PC_Imm_dut;
wire [31:0] PC_Four_ref,PC_Four_dut;
wire [31:0] BrPC_ref,BrPC_dut;
wire PcSel_ref,PcSel_dut;
RefModule oracle(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut} !== {PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref},{PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut});end
 end end endtask
initial begin
#1;Cur_PC='1;Imm='1;JalrSel='1;Branch='1;AluResult='1;#1;Cur_PC=0;Imm=0;JalrSel=0;Branch=0;AluResult=0;#1;checking=1;
for(i=0;i<4096;i=i+1) begin {JalrSel,Branch}=i;Cur_PC=i>>3;Imm=(i%3==0)?32'hffffffff:rng();AluResult=(rng()&32'hfffffffe)|((i>>2)&1);#2;check;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
