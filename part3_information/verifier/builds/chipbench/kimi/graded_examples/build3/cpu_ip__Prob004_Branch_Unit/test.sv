`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC; reg [31:0] Imm,AluResult; reg JalrSel,Branch;
wire [31:0] PC_Imm_ref,PC_Imm_dut;
wire [31:0] PC_Four_ref,PC_Four_dut;
wire [31:0] BrPC_ref,BrPC_dut;
wire PcSel_ref,PcSel_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.Cur_PC(Cur_PC),.Imm(Imm),.AluResult(AluResult),.JalrSel(JalrSel),.Branch(Branch),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule dut(.Cur_PC(Cur_PC),.Imm(Imm),.AluResult(AluResult),.JalrSel(JalrSel),.Branch(Branch),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
task sample;begin #1;samples=samples+1;if({PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref} !== {PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin Cur_PC=$urandom; Imm=$urandom; AluResult=$urandom; JalrSel=$urandom; Branch=$urandom; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
