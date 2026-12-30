`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [6:0] Opcode=0;
  wire ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,Branch,JalrSel;
  wire [1:0] ALUOp,RWSel;
  wire rALUSrc,rMemtoReg,rRegWrite,rMemRead,rMemWrite,rBranch,rJalrSel;
  wire [1:0] rALUOp,rRWSel;
  integer errors=0,samples=0,i;
  RefModule refm(.Opcode(Opcode),.ALUSrc(rALUSrc),.MemtoReg(rMemtoReg),.RegWrite(rRegWrite),.MemRead(rMemRead),.MemWrite(rMemWrite),.ALUOp(rALUOp),.Branch(rBranch),.JalrSel(rJalrSel),.RWSel(rRWSel));
  TopModule dut(.Opcode(Opcode),.ALUSrc(ALUSrc),.MemtoReg(MemtoReg),.RegWrite(RegWrite),.MemRead(MemRead),.MemWrite(MemWrite),.ALUOp(ALUOp),.Branch(Branch),.JalrSel(JalrSel),.RWSel(RWSel));
  always @(negedge clk) begin
    samples=samples+1;
    if ({ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} !== {rALUSrc,rMemtoReg,rRegWrite,rMemRead,rMemWrite,rALUOp,rBranch,rJalrSel,rRWSel}) errors=errors+1;
  end
  initial begin
    for(i=0;i<128;i=i+1) begin @(posedge clk); Opcode<=i; end
    repeat(2) @(posedge clk); $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #20000; $display("TIMEOUT"); $finish; end
endmodule
