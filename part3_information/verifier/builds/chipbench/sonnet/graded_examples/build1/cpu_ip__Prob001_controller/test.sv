`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg [6:0] Opcode;
  wire ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
  wire ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
  wire [1:0] ALUOp_r, RWSel_r, ALUOp_d, RWSel_d;

  RefModule u_ref (.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r),
                   .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r), .Branch(Branch_r),
                   .JalrSel(JalrSel_r), .RWSel(RWSel_r));
  TopModule u_dut (.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d),
                   .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d), .Branch(Branch_d),
                   .JalrSel(JalrSel_d), .RWSel(RWSel_d));

  wire [10:0] vr = {ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, ALUOp_r, Branch_r, JalrSel_r, RWSel_r};
  wire [10:0] vd = {ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, ALUOp_d, Branch_d, JalrSel_d, RWSel_d};

  // The prompt defines the control word of the nine RISC-V opcodes it lists, and states that ALUSrc is
  // 0 for every other opcode.  For any other opcode the remaining outputs are unspecified (not compared).
  function automatic bit is_defined(input [6:0] op);
    is_defined = (op == 7'b0110011) || (op == 7'b0010011) || (op == 7'b0000011) || (op == 7'b0100011) ||
                 (op == 7'b1100011) || (op == 7'b1101111) || (op == 7'b1100111) || (op == 7'b0110111) ||
                 (op == 7'b0010111);
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    reg [10:0] m;
    integer i;
    reg bad;
    if (chk_en) begin
      samples++;
      bad = 0;
      m = is_defined(Opcode) ? 11'h7FF : 11'h400;   // bit 10 = ALUSrc
      for (i = 0; i < 11; i++)
        if (m[i] && vr[i] !== 1'bx && vr[i] !== 1'bz && vr[i] !== vd[i]) bad = 1;
      if (bad) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t op=%b ref=%b dut=%b  {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel}",
                   $time, Opcode, vr, vd);
      end
    end
  endtask

  task automatic apply(input [6:0] op);
    begin
      Opcode = op;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  integer a, b;
  reg [6:0] defs [0:8];
  initial begin
    defs[0] = 7'b0110011; defs[1] = 7'b0010011; defs[2] = 7'b0000011; defs[3] = 7'b0100011;
    defs[4] = 7'b1100011; defs[5] = 7'b1101111; defs[6] = 7'b1100111; defs[7] = 7'b0110111;
    defs[8] = 7'b0010111;
    Opcode = 7'b0;
    #1 chk_en = 1;
    // each defined opcode, then all 128 opcodes in order
    for (a = 0; a < 9; a++) apply(defs[a]);
    for (a = 0; a < 128; a++) apply(a[6:0]);
    // every ordered pair of opcodes (catches state-holding / latch-like decoding)
    for (a = 0; a < 128; a++)
      for (b = 0; b < 128; b++) begin
        Opcode = a[6:0]; #10;      // settle (not sampled here)
        apply(b[6:0]);
      end
    // defined opcodes followed by undefined neighbours (single-bit flips) and back
    for (a = 0; a < 9; a++)
      for (b = 0; b < 7; b++) begin
        apply(defs[a]);
        apply(defs[a] ^ (7'b1 << b));
        apply(defs[a]);
      end
    // random
    for (a = 0; a < 1000; a++) apply($urandom);
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
