`timescale 1ns/1ps
module tb;
  reg [6:0] Opcode;
  wire ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
  wire [1:0] ALUOp_r, RWSel_r;
  wire ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
  wire [1:0] ALUOp_d, RWSel_d;
  integer errors = 0;
  integer samples = 0;

  RefModule r(.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r),
    .RegWrite(RegWrite_r), .MemRead(MemRead_r), .MemWrite(MemWrite_r),
    .ALUOp(ALUOp_r), .Branch(Branch_r), .JalrSel(JalrSel_r), .RWSel(RWSel_r));
  TopModule d(.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d),
    .RegWrite(RegWrite_d), .MemRead(MemRead_d), .MemWrite(MemWrite_d),
    .ALUOp(ALUOp_d), .Branch(Branch_d), .JalrSel(JalrSel_d), .RWSel(RWSel_d));

  task automatic apply;
    input [6:0] op;
    begin
      Opcode = op;
      #1;
      samples = samples + 1;
      if ({ALUSrc_r,MemtoReg_r,RegWrite_r,MemRead_r,MemWrite_r,ALUOp_r,Branch_r,JalrSel_r,RWSel_r} !==
          {ALUSrc_d,MemtoReg_d,RegWrite_d,MemRead_d,MemWrite_d,ALUOp_d,Branch_d,JalrSel_d,RWSel_d}) begin
        errors = errors + 1;
        if (errors < 6) $display("Mismatch opcode=%b time=%0t", op, $time);
      end
    end
  endtask

  integer k;
  initial begin
    Opcode = 7'd0;
    apply(7'b0110111); // LUI
    apply(7'b0010111); // AUIPC
    apply(7'b1101111); // JAL
    apply(7'b1100111); // JALR
    apply(7'b1100011); // branch
    apply(7'b0000011); // load
    apply(7'b0100011); // store
    apply(7'b0010011); // immediate
    apply(7'b0110011); // register-register
    for (k = 0; k < 1000; k = k + 1) begin
      case ($urandom % 9)
        0: apply(7'b0110111);
        1: apply(7'b0010111);
        2: apply(7'b1101111);
        3: apply(7'b1100111);
        4: apply(7'b1100011);
        5: apply(7'b0000011);
        6: apply(7'b0100011);
        7: apply(7'b0010011);
        default: apply(7'b0110011);
      endcase
    end
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
