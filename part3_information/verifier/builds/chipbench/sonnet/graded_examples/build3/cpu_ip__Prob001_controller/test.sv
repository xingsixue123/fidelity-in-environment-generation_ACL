`timescale 1ns/1ps
module tb;
  reg  [6:0] Opcode;
  wire ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
  wire [1:0] ALUOp_r, RWSel_r;
  wire ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
  wire [1:0] ALUOp_d, RWSel_d;

  RefModule u_ref (.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r),
                   .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r), .Branch(Branch_r),
                   .JalrSel(JalrSel_r), .RWSel(RWSel_r));
  TopModule u_dut (.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d),
                   .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d), .Branch(Branch_d),
                   .JalrSel(JalrSel_d), .RWSel(RWSel_d));

  wire [10:0] vr = {ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, ALUOp_r, Branch_r, JalrSel_r, RWSel_r};
  wire [10:0] vd = {ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, ALUOp_d, Branch_d, JalrSel_d, RWSel_d};

  integer errors = 0;
  integer samples = 0;

  // reference bits that are X/Z are don't-care; a candidate X/Z on a known reference bit is a mismatch
  function automatic bit same(input [10:0] r, input [10:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 11; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(vr, vd)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t Opcode=%b ref=%b dut=%b", $time, Opcode, vr, vd);
      end
    end
  endtask

  task automatic apply(input [6:0] op);
    begin
      Opcode = op;
      #1 check;
      #2 check;
      #2;
    end
  endtask

  integer a, b, k;
  reg [31:0] seed = 32'h1badcafe;
  initial begin
    Opcode = 7'b0000000;
    #5;
    // every opcode in ascending / descending order
    for (a = 0; a < 128; a = a + 1) apply(a[6:0]);
    for (a = 127; a >= 0; a = a - 1) apply(a[6:0]);
    // every ordered pair of opcodes (catches latches / stale values / history dependence)
    for (a = 0; a < 128; a = a + 1)
      for (b = 0; b < 128; b = b + 1) begin
        apply(a[6:0]);
        apply(b[6:0]);
      end
    // pseudo-random sequence
    for (k = 0; k < 3000; k = k + 1) apply($random(seed));
    // single-bit-flip neighbours of the defined opcodes
    for (a = 0; a < 128; a = a + 1)
      for (b = 0; b < 7; b = b + 1) begin
        apply(a[6:0]);
        apply(a[6:0] ^ (7'd1 << b));
      end
    #10 $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
