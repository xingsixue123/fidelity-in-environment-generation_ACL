`timescale 1ps/1ps
module tb;
  logic [8:0] Cur_PC; logic [31:0] Imm,AluResult; logic JalrSel,Branch;
  wire [31:0] PC_Imm,PC_Four,BrPC,rPC_Imm,rPC_Four,rBrPC; wire PcSel,rPcSel;
  integer errors=0,samples=0,k;
  RefModule refm(Cur_PC,Imm,JalrSel,Branch,AluResult,PC_Imm,PC_Four,BrPC,PcSel);
  TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(rPC_Imm),.PC_Four(rPC_Four),.BrPC(rBrPC),.PcSel(rPcSel));
  initial begin
    Cur_PC=0;Imm=0;AluResult=0;JalrSel=0;Branch=0;
    for(k=0;k<2000;k=k+1) begin
      Cur_PC=$urandom;Imm=$urandom;AluResult=$urandom;JalrSel=$urandom;Branch=$urandom;#1;
      samples=samples+1;if({PC_Imm,PC_Four,BrPC,PcSel}!={rPC_Imm,rPC_Four,rBrPC,rPcSel}) begin
        if({PC_Imm,PC_Four,BrPC,PcSel}!=={rPC_Imm,rPC_Four,rBrPC,rPcSel}) errors=errors+1; end
    end
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
