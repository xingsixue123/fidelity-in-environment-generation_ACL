`timescale 1ns/1ps
module tb;
reg [6:0] Opcode;
wire ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,Branch,JalrSel;
wire [1:0] ALUOp,RWSel;
wire rALUSrc,rMemtoReg,rRegWrite,rMemRead,rMemWrite,rBranch,rJalrSel;
wire [1:0] rALUOp,rRWSel;
integer errors=0,samples=0,i;
TopModule dut(Opcode,ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel);
RefModule refm(Opcode,rALUSrc,rMemtoReg,rRegWrite,rMemRead,rMemWrite,rALUOp,rBranch,rJalrSel,rRWSel);
initial begin
  for(i=0;i<128;i=i+1) begin Opcode=i; #1; samples=samples+1;
    if({ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} !==
       {rALUSrc,rMemtoReg,rRegWrite,rMemRead,rMemWrite,rALUOp,rBranch,rJalrSel,rRWSel}) errors=errors+1;
  end
  $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
