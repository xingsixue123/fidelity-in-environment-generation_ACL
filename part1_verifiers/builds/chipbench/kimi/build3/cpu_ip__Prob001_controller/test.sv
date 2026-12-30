`timescale 1ps/1ps
module tb;
  logic [6:0] Opcode; wire ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,Branch,JalrSel;
  wire [1:0] ALUOp,RWSel; wire rALUSrc,rMemtoReg,rRegWrite,rMemRead,rMemWrite,rBranch,rJalrSel;
  wire [1:0] rALUOp,rRWSel; integer errors=0,samples=0,k;logic[6:0]opcodes[0:8];
  RefModule refm(Opcode,ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel);
  TopModule dut(.Opcode(Opcode),.ALUSrc(rALUSrc),.MemtoReg(rMemtoReg),.RegWrite(rRegWrite),.MemRead(rMemRead),.MemWrite(rMemWrite),.ALUOp(rALUOp),.Branch(rBranch),.JalrSel(rJalrSel),.RWSel(rRWSel));
  initial begin
    opcodes[0]=7'h03;opcodes[1]=7'h23;opcodes[2]=7'h33;opcodes[3]=7'h13;opcodes[4]=7'h63;
    opcodes[5]=7'h6f;opcodes[6]=7'h67;opcodes[7]=7'h37;opcodes[8]=7'h17;
    for(k=0;k<9;k=k+1) begin Opcode=opcodes[k]; #1; samples=samples+1;
      if({ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} !== {rALUSrc,rMemtoReg,rRegWrite,rMemRead,rMemWrite,rALUOp,rBranch,rJalrSel,rRWSel}) errors=errors+1;
    end
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
