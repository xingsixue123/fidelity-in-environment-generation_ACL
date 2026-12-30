`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg [6:0] Opcode;
  wire ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
  wire [1:0] ALUOp_r, RWSel_r;
  wire ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
  wire [1:0] ALUOp_d, RWSel_d;

  RefModule ref_i (.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r),
                   .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r), .Branch(Branch_r),
                   .JalrSel(JalrSel_r), .RWSel(RWSel_r));
  TopModule dut_i (.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d),
                   .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d), .Branch(Branch_d),
                   .JalrSel(JalrSel_d), .RWSel(RWSel_d));

  // reference X is don't-care per bit (wildcard equality), DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [12:0] vr = {ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, ALUOp_r, Branch_r, JalrSel_r, RWSel_r};
  wire [12:0] vd = {ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, ALUOp_d, Branch_d, JalrSel_d, RWSel_d};

  integer errors = 0, samples = 0;
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({243'b0, vr}, {243'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  integer n, k;
  initial begin
    Opcode <= 7'b0;
    @(posedge clk); #2;
    // all 128 opcodes in order, twice (reverse the second time), then random (all outputs compared)
    for (n = 0; n < 128; n = n + 1) begin Opcode = n[6:0]; @(posedge clk); #2; end
    for (n = 127; n >= 0; n = n - 1) begin Opcode = n[6:0]; @(posedge clk); #2; end
    for (n = 0; n < 1500; n = n + 1) begin Opcode = $urandom; @(posedge clk); #2; end
    // single-bit neighbours of every listed opcode
    for (n = 0; n < 9; n = n + 1) begin
      case (n)
        0: k = 7'b0110011; 1: k = 7'b0010011; 2: k = 7'b0000011; 3: k = 7'b0100011; 4: k = 7'b1100011;
        5: k = 7'b1101111; 6: k = 7'b1100111; 7: k = 7'b0110111; default: k = 7'b0010111;
      endcase
      Opcode = k[6:0]; @(posedge clk); #2;
      begin : nb
        integer b;
        for (b = 0; b < 7; b = b + 1) begin Opcode = k[6:0] ^ (7'b1 << b); @(posedge clk); #2; end
      end
    end
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
