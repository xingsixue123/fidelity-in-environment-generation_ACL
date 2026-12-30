`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [8:0] Cur_PC; reg [31:0] Imm,AluResult; reg JalrSel,Branch;
  wire [31:0] PC_Imm,PC_Four,BrPC,rPC_Imm,rPC_Four,rBrPC; wire PcSel,rPcSel;
  integer errors=0,samples=0,i;
  RefModule refdut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(rPC_Imm),.PC_Four(rPC_Four),.BrPC(rBrPC),.PcSel(rPcSel));
  TopModule dut(.*);
  task check; begin #1; samples=samples+1; if({PC_Imm,PC_Four,BrPC,PcSel} !== {rPC_Imm,rPC_Four,rBrPC,rPcSel}) errors=errors+1; end endtask
  initial begin
    Cur_PC=0; Imm=0; AluResult=0; JalrSel=0; Branch=0; check;
    Cur_PC=9'h1ff; Imm=32'hfffffffc; AluResult=32'h12345679; JalrSel=0; Branch=1; check;
    JalrSel=1; Branch=0; check;
    JalrSel=1; Branch=1; AluResult=32'h87654320; check;
    for(i=0;i<500;i=i+1) begin Cur_PC=$urandom; Imm=$urandom; AluResult=$urandom; JalrSel=$urandom; Branch=$urandom; check; end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000; $display("TIMEOUT"); $finish; end
endmodule
