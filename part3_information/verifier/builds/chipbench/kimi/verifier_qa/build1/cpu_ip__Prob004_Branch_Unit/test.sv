`timescale 1ns/1ps
module tb;
reg[8:0]Cur_PC;reg[31:0]Imm,AluResult;reg JalrSel,Branch;wire[31:0]pir,pfr,brr,pid,pfd,brd;wire psr,psd;integer errors=0,samples=0,i;
RefModule refm(Cur_PC,Imm,JalrSel,Branch,AluResult,pir,pfr,brr,psr);TopModule dut(Cur_PC,Imm,JalrSel,Branch,AluResult,pid,pfd,brd,psd);
initial begin for(i=0;i<2000;i=i+1)begin Cur_PC=$urandom;Imm=$urandom;AluResult=$urandom;JalrSel=$urandom;Branch=$urandom;#1;samples=samples+1;if({pir,pfr,brr,psr}!=={pid,pfd,brd,psd})errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
