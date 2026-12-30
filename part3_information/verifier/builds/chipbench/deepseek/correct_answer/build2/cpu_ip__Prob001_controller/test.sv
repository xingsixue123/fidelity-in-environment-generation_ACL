`timescale 1ns/1ps
module tb;

  reg [6:0] Opcode;
  wire ALUSrc_ref, ALUSrc_dut;
  wire MemtoReg_ref, MemtoReg_dut;
  wire RegWrite_ref, RegWrite_dut;
  wire MemRead_ref, MemRead_dut;
  wire MemWrite_ref, MemWrite_dut;
  wire [1:0] ALUOp_ref, ALUOp_dut;
  wire Branch_ref, Branch_dut;
  wire JalrSel_ref, JalrSel_dut;
  wire [1:0] RWSel_ref, RWSel_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref} !== {ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref}, {ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut});
      end
    end
  endtask

  RefModule ref_module (
      .Opcode(Opcode),
      .ALUSrc(ALUSrc_ref),
      .MemtoReg(MemtoReg_ref),
      .RegWrite(RegWrite_ref),
      .MemRead(MemRead_ref),
      .MemWrite(MemWrite_ref),
      .ALUOp(ALUOp_ref),
      .Branch(Branch_ref),
      .JalrSel(JalrSel_ref),
      .RWSel(RWSel_ref)
  );
  TopModule dut (
      .Opcode(Opcode),
      .ALUSrc(ALUSrc_dut),
      .MemtoReg(MemtoReg_dut),
      .RegWrite(RegWrite_dut),
      .MemRead(MemRead_dut),
      .MemWrite(MemWrite_dut),
      .ALUOp(ALUOp_dut),
      .Branch(Branch_dut),
      .JalrSel(JalrSel_dut),
      .RWSel(RWSel_dut)
  );

  initial begin
    Opcode = 0;
    begin : stim_blk
      integer i, j;
      reg [6:0] ops [0:8];
      ops[0] = 7'b0110011;  // R-type
      ops[1] = 7'b0010011;  // I-type
      ops[2] = 7'b0000011;  // LW
      ops[3] = 7'b0100011;  // SW
      ops[4] = 7'b1100011;  // branch
      ops[5] = 7'b1101111;  // JAL
      ops[6] = 7'b1100111;  // JALR
      ops[7] = 7'b0110111;  // LUI
      ops[8] = 7'b0010111;  // AUIPC
      for (j = 0; j < 3; j = j + 1) begin
        for (i = 0; i < 9; i = i + 1) begin
          Opcode = ops[i];
          #1; check;
        end
      end
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
