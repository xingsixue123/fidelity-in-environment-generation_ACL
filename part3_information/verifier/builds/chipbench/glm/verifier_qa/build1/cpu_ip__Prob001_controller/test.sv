`timescale 1ps/1ps
module tb;
  reg clk=0;
  reg [6:0] Opcode;
  logic ALUSrc_ref,ALUSrc_dut,MemtoReg_ref,MemtoReg_dut,RegWrite_ref,RegWrite_dut,MemRead_ref,MemRead_dut,MemWrite_ref,MemWrite_dut,Branch_ref,Branch_dut,JalrSel_ref,JalrSel_dut;
  logic [1:0] ALUOp_ref,ALUOp_dut,RWSel_ref,RWSel_dut;
  integer errors=0, samples=0, i;
  always #5 clk=~clk;
  RefModule u_ref(.Opcode(Opcode),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
  TopModule dut(.Opcode(Opcode),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));
  task compare;
    begin
      samples++;
      if (ALUSrc_dut !== ALUSrc_ref || MemtoReg_dut !== MemtoReg_ref ||
          RegWrite_dut !== RegWrite_ref || MemRead_dut !== MemRead_ref ||
          MemWrite_dut !== MemWrite_ref || Branch_dut !== Branch_ref ||
          JalrSel_dut !== JalrSel_ref || ALUOp_dut !== ALUOp_ref ||
          RWSel_dut !== RWSel_ref) errors++;
    end
  endtask
  initial begin
    for(i=0;i<256;i++) begin @(negedge clk); Opcode=i[6:0]; #1 compare; end
    #2 $finish;
  end
  initial begin #10000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
