`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [6:0] Opcode;
  wire  ref_ALUSrc, dut_ALUSrc;
  wire  ref_MemtoReg, dut_MemtoReg;
  wire  ref_RegWrite, dut_RegWrite;
  wire  ref_MemRead, dut_MemRead;
  wire  ref_MemWrite, dut_MemWrite;
  wire [1:0] ref_ALUOp, dut_ALUOp;
  wire  ref_Branch, dut_Branch;
  wire  ref_JalrSel, dut_JalrSel;
  wire [1:0] ref_RWSel, dut_RWSel;
  RefModule ref_inst (.Opcode(Opcode), .ALUSrc(ref_ALUSrc), .MemtoReg(ref_MemtoReg), .RegWrite(ref_RegWrite), .MemRead(ref_MemRead), .MemWrite(ref_MemWrite), .ALUOp(ref_ALUOp), .Branch(ref_Branch), .JalrSel(ref_JalrSel), .RWSel(ref_RWSel));
  TopModule dut_inst (.Opcode(Opcode), .ALUSrc(dut_ALUSrc), .MemtoReg(dut_MemtoReg), .RegWrite(dut_RegWrite), .MemRead(dut_MemRead), .MemWrite(dut_MemWrite), .ALUOp(dut_ALUOp), .Branch(dut_Branch), .JalrSel(dut_JalrSel), .RWSel(dut_RWSel));
  task check;
    begin
      samples=samples+1;
      if ({ref_ALUSrc, ref_MemtoReg, ref_RegWrite, ref_MemRead, ref_MemWrite, ref_ALUOp, ref_Branch, ref_JalrSel, ref_RWSel} !== {dut_ALUSrc, dut_MemtoReg, dut_RegWrite, dut_MemRead, dut_MemWrite, dut_ALUOp, dut_Branch, dut_JalrSel, dut_RWSel}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial Opcode=0;
  initial begin
    #2;
    repeat (800) begin
      #5;
      case ($urandom%9)
        0: Opcode=7'b0110011;
        1: Opcode=7'b0010011;
        2: Opcode=7'b0000011;
        3: Opcode=7'b0100011;
        4: Opcode=7'b1100011;
        5: Opcode=7'b1101111;
        6: Opcode=7'b1100111;
        7: Opcode=7'b0110111;
        8: Opcode=7'b0010111;
      endcase
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
