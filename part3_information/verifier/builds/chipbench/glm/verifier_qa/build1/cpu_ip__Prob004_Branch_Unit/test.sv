`timescale 1ps/1ps
module tb;
  reg clk=0; reg [8:0] Cur_PC; reg [31:0] Imm,AluResult; reg JalrSel,Branch;
  logic [31:0] PC_Imm_ref,PC_Imm_dut,PC_Four_ref,PC_Four_dut,BrPC_ref,BrPC_dut; logic PcSel_ref,PcSel_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
  TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
  always @(posedge clk) begin #1; samples++;
    if(PC_Imm_dut!==PC_Imm_ref || PC_Four_dut!==PC_Four_ref ||
       PcSel_dut!==PcSel_ref || BrPC_dut!==BrPC_ref) errors++;
  end
  initial begin
    for(i=0;i<1000;i++) begin @(negedge clk); Cur_PC=$urandom; Imm=$urandom; AluResult=$urandom; JalrSel=$urandom&1; Branch=$urandom&1; end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
