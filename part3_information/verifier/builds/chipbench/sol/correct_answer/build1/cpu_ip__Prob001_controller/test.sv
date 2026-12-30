`timescale 1ns/1ps
module tb;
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
  RefModule ref_u (.Opcode(Opcode), .ALUSrc(ref_ALUSrc), .MemtoReg(ref_MemtoReg), .RegWrite(ref_RegWrite), .MemRead(ref_MemRead), .MemWrite(ref_MemWrite), .ALUOp(ref_ALUOp), .Branch(ref_Branch), .JalrSel(ref_JalrSel), .RWSel(ref_RWSel));
  TopModule dut_u (.Opcode(Opcode), .ALUSrc(dut_ALUSrc), .MemtoReg(dut_MemtoReg), .RegWrite(dut_RegWrite), .MemRead(dut_MemRead), .MemWrite(dut_MemWrite), .ALUOp(dut_ALUOp), .Branch(dut_Branch), .JalrSel(dut_JalrSel), .RWSel(dut_RWSel));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_ALUSrc !== dut_ALUSrc) || (ref_MemtoReg !== dut_MemtoReg) || (ref_RegWrite !== dut_RegWrite) || (ref_MemRead !== dut_MemRead) || (ref_MemWrite !== dut_MemWrite) || (ref_ALUOp !== dut_ALUOp) || (ref_Branch !== dut_Branch) || (ref_JalrSel !== dut_JalrSel) || (ref_RWSel !== dut_RWSel)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial Opcode=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<500;i=i+1) begin
      Opcode=(i<128)?i:$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
