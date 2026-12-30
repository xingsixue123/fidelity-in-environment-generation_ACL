`timescale 1ns/1ps
module tb;
 reg [8:0] Cur_PC;reg [31:0] Imm,AluResult;reg JalrSel,Branch;
 wire [31:0] PC_Imm,PC_Four,BrPC,rPC_Imm,rPC_Four,rBrPC;wire PcSel,rPcSel;
 integer errors=0,samples=0,i;
 RefModule refd(Cur_PC,Imm,JalrSel,Branch,AluResult,rPC_Imm,rPC_Four,rBrPC,rPcSel);
 TopModule dut(Cur_PC,Imm,JalrSel,Branch,AluResult,PC_Imm,PC_Four,BrPC,PcSel);
 task check;begin #1;samples=samples+1;if({PC_Imm,PC_Four,BrPC,PcSel}!=={rPC_Imm,rPC_Four,rBrPC,rPcSel})errors=errors+1;end endtask
 initial begin
  Cur_PC=0;Imm=0;AluResult=0;JalrSel=0;Branch=0;check;
  for(i=0;i<16;i=i+1)begin Cur_PC=$urandom;Imm=$urandom;AluResult=i;JalrSel=i[0];Branch=i[1];check;end
  repeat(500)begin Cur_PC=$urandom;Imm=$urandom;AluResult=$urandom;JalrSel=$urandom;Branch=$urandom;check;end $finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
