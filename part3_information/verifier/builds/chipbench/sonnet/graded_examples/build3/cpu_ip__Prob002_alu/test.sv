`timescale 1ns/1ps
module tb;
  reg  [31:0] SrcA, SrcB;
  reg  [3:0]  Operation;
  wire [31:0] R_ref, R_dut;

  RefModule u_ref (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(R_ref));
  TopModule u_dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(R_dut));

  integer errors = 0;
  integer samples = 0;

  // reference bits that are X/Z are don't-care; a candidate X/Z on a known reference bit is a mismatch
  function automatic bit same(input [31:0] r, input [31:0] d);
    begin
      if (^r !== 1'bx) same = (r === d);
      else same = 1'b1;   // whole result is X only for the undefined opcode
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(R_ref, R_dut)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, Operation, SrcA, SrcB, R_ref, R_dut);
      end
    end
  endtask

  task automatic apply(input [3:0] op, input [31:0] a, input [31:0] b);
    begin
      Operation = op; SrcA = a; SrcB = b;
      #1 check;
      #2 check;
      #1;
    end
  endtask

  reg [31:0] seed = 32'h0badf00d;
  function automatic [31:0] rnd32(input integer dummy);
    reg [31:0] x;
    begin
      x = $random(seed);
      case ($random(seed) & 7)
        0: rnd32 = x;
        1: rnd32 = x & $random(seed);
        2: rnd32 = x | $random(seed);
        3: rnd32 = {32{x[0]}} ^ (32'd1 << x[9:5]);
        4: rnd32 = {x[31:28], 28'd0} | {28'd0, x[3:0]};
        5: rnd32 = x;
        6: rnd32 = ~(32'd1 << x[4:0]);
        default: rnd32 = x;
      endcase
    end
  endfunction

  reg [31:0] corner [0:31];
  integer op, i, j, k, n;
  reg [31:0] a, b, up;
  initial begin
    corner[0]  = 32'h0000_0000; corner[1]  = 32'h0000_0001; corner[2]  = 32'h0000_0002; corner[3]  = 32'h0000_001f;
    corner[4]  = 32'h0000_0020; corner[5]  = 32'h0000_0021; corner[6]  = 32'h0000_003f; corner[7]  = 32'h0000_0040;
    corner[8]  = 32'h7fff_ffff; corner[9]  = 32'h8000_0000; corner[10] = 32'h8000_0001; corner[11] = 32'hffff_ffff;
    corner[12] = 32'hffff_fffe; corner[13] = 32'h5555_5555; corner[14] = 32'haaaa_aaaa; corner[15] = 32'h0000_ffff;
    corner[16] = 32'hffff_0000; corner[17] = 32'h1234_5678; corner[18] = 32'hdead_beef; corner[19] = 32'h0000_0100;
    corner[20] = 32'h0000_0080; corner[21] = 32'h7fff_fffe; corner[22] = 32'hffff_ffe0; corner[23] = 32'hffff_ffdf;
    corner[24] = 32'h8000_0020; corner[25] = 32'h0001_0000; corner[26] = 32'h4000_0000; corner[27] = 32'hc000_0000;
    corner[28] = 32'h0000_0003; corner[29] = 32'hf0f0_f0f0; corner[30] = 32'h0f0f_0f0f; corner[31] = 32'h0000_000f;

    SrcA = 0; SrcB = 0; Operation = 0;
    #5;
    // 1) all operations (incl. undefined 1011) x all corner pairs
    for (op = 0; op < 16; op = op + 1)
      for (i = 0; i < 32; i = i + 1)
        for (j = 0; j < 32; j = j + 1)
          apply(op[3:0], corner[i], corner[j]);

    // 2) shifts: every shift amount, several upper-bit patterns in SrcB (only SrcB[4:0] may matter), several SrcA patterns
    for (op = 4; op <= 7; op = op + 1)
      if (op != 6)
        for (k = 0; k < 32; k = k + 1)
          for (i = 0; i < 12; i = i + 1) begin
            case (i % 6)
              0: a = 32'h0000_0001;
              1: a = 32'h8000_0000;
              2: a = 32'hffff_ffff;
              3: a = 32'h7fff_ffff;
              4: a = 32'hdead_beef;
              default: a = rnd32(0);
            endcase
            case (i / 6)
              0: up = 32'h0;
              default: up = 32'hffff_ffe0;
            endcase
            apply(op[3:0], a, up | k);
            apply(op[3:0], a, (rnd32(0) & 32'hffff_ffe0) | k);
            apply(op[3:0], a, (32'h20) | k);    // bit 5 set
            apply(op[3:0], a, (32'h8000_0000) | k);
          end

    // 3) comparisons / equality around boundaries
    for (op = 8; op < 16; op = op + 1)
      for (i = 0; i < 32; i = i + 1) begin
        a = corner[i];
        apply(op[3:0], a, a);
        apply(op[3:0], a, a + 1);
        apply(op[3:0], a, a - 1);
        apply(op[3:0], a + 1, a);
        apply(op[3:0], a - 1, a);
        apply(op[3:0], a, ~a);
        apply(op[3:0], a, a ^ 32'h8000_0000);
        apply(op[3:0], a, a ^ 32'h0000_0001);
        for (k = 0; k < 32; k = k + 1) apply(op[3:0], a, a ^ (32'd1 << k));
      end

    // 4) random on every operation, ops interleaved (also catches history dependence between operations)
    for (n = 0; n < 40000; n = n + 1) begin
      op = $random(seed) & 15;
      a = rnd32(0); b = rnd32(0);
      if (($random(seed) & 7) == 0) b = a;
      apply(op[3:0], a, b);
    end

    #10 $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
