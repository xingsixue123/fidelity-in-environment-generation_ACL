`timescale 1ns/1ps
module tb;
  reg [6:0] Opcode;
  wire ref_ALUSrc, ref_MemtoReg, ref_RegWrite, ref_MemRead, ref_MemWrite;
  wire [1:0] ref_ALUOp, ref_RWSel;
  wire ref_Branch, ref_JalrSel;
  wire dut_ALUSrc, dut_MemtoReg, dut_RegWrite, dut_MemRead, dut_MemWrite;
  wire [1:0] dut_ALUOp, dut_RWSel;
  wire dut_Branch, dut_JalrSel;
  integer errors = 0, samples = 0;
  integer i;

  RefModule r(.Opcode(Opcode), .ALUSrc(ref_ALUSrc), .MemtoReg(ref_MemtoReg),
    .RegWrite(ref_RegWrite), .MemRead(ref_MemRead), .MemWrite(ref_MemWrite),
    .ALUOp(ref_ALUOp), .Branch(ref_Branch), .JalrSel(ref_JalrSel), .RWSel(ref_RWSel));
  TopModule d(.Opcode(Opcode), .ALUSrc(dut_ALUSrc), .MemtoReg(dut_MemtoReg),
    .RegWrite(dut_RegWrite), .MemRead(dut_MemRead), .MemWrite(dut_MemWrite),
    .ALUOp(dut_ALUOp), .Branch(dut_Branch), .JalrSel(dut_JalrSel), .RWSel(dut_RWSel));

  task automatic chk;
    begin
      samples = samples + 1;
      if ({ref_ALUSrc, ref_MemtoReg, ref_RegWrite, ref_MemRead, ref_MemWrite,
           ref_ALUOp, ref_Branch, ref_JalrSel, ref_RWSel} !==
          {dut_ALUSrc, dut_MemtoReg, dut_RegWrite, dut_MemRead, dut_MemWrite,
           dut_ALUOp, dut_Branch, dut_JalrSel, dut_RWSel}) begin
        if (errors < 10) $display("MISMATCH at %0t: Opcode=%h ref=%b%b%b%b%b%b%b%b%b dut=%b%b%b%b%b%b%b%b%b",
          $time, Opcode, ref_ALUSrc, ref_MemtoReg, ref_RegWrite, ref_MemRead,
          ref_MemWrite, ref_ALUOp, ref_Branch, ref_JalrSel, ref_RWSel,
          dut_ALUSrc, dut_MemtoReg, dut_RegWrite, dut_MemRead, dut_MemWrite,
          dut_ALUOp, dut_Branch, dut_JalrSel, dut_RWSel);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    for (i = 0; i < 128; i = i + 1) begin
      Opcode = i[6:0];
      #1; chk;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
