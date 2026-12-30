`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [8:0] Cur_PC=0; reg [31:0] Imm=0,AluResult=0; reg JalrSel=0,Branch=0;
  wire [31:0] PC_Imm,PC_Four,BrPC,rPC_Imm,rPC_Four,rBrPC; wire PcSel,rPcSel;
  integer errors=0,samples=0,i;
  RefModule refm(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(rPC_Imm),.PC_Four(rPC_Four),.BrPC(rBrPC),.PcSel(rPcSel));
  TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm),.PC_Four(PC_Four),.BrPC(BrPC),.PcSel(PcSel));
  always @(negedge clk) begin samples=samples+1; if({PC_Imm,PC_Four,BrPC,PcSel}!=={rPC_Imm,rPC_Four,rBrPC,rPcSel}) errors=errors+1; end
  initial begin
    for(i=0;i<600;i=i+1) begin
      @(posedge clk); Cur_PC<=$urandom; Imm<=$urandom; AluResult<=$urandom; JalrSel<=$urandom; Branch<=$urandom;
    end
    @(posedge clk); Cur_PC<=9'h1ff; Imm<=32'hffffffff; JalrSel<=0; Branch<=1; AluResult<=1;
    repeat(2) @(posedge clk); $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #100000; $display("TIMEOUT"); $finish; end
endmodule
