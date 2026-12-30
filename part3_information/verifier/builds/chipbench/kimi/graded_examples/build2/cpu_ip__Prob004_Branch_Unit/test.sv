`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC;reg [31:0] Imm,AluResult;reg JalrSel,Branch;
wire [31:0] PC_Imm,PC_Four,BrPC,rPC_Imm,rPC_Four,rBrPC;wire PcSel,rPcSel;
integer errors=0,samples=0,i;
TopModule dut(Cur_PC,Imm,JalrSel,Branch,AluResult,PC_Imm,PC_Four,BrPC,PcSel);
RefModule refm(Cur_PC,Imm,JalrSel,Branch,AluResult,rPC_Imm,rPC_Four,rBrPC,rPcSel);
initial begin for(i=0;i<2000;i=i+1)begin
 Cur_PC=$urandom;Imm=$urandom;AluResult=$urandom;JalrSel=$urandom;Branch=$urandom;
 if(i<8)begin JalrSel=i[2];Branch=i[1];AluResult={31'd0,i[0]};end
 #1;samples=samples+1;if({PC_Imm,PC_Four,BrPC,PcSel}!={rPC_Imm,rPC_Four,rBrPC,rPcSel} &&
   {PC_Imm,PC_Four,BrPC,PcSel}!=={rPC_Imm,rPC_Four,rBrPC,rPcSel})errors=errors+1;
 end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
