`timescale 1ns/1ps
module tb;
reg [6:0] Opcode;
wire [1:0] ALUOp_ref,ALUOp_dut;
wire [1:0] RWSel_ref,RWSel_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.Opcode(Opcode),.ALUOp(ALUOp_ref),.RWSel(RWSel_ref),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref));
TopModule dut(.Opcode(Opcode),.ALUOp(ALUOp_dut),.RWSel(RWSel_dut),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut));
task sample;begin #1;samples=samples+1;if({ALUOp_ref,RWSel_ref,ALUSrc_ref,MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,Branch_ref,JalrSel_ref} !== {ALUOp_dut,RWSel_dut,ALUSrc_dut,MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,Branch_dut,JalrSel_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin Opcode=$urandom; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
