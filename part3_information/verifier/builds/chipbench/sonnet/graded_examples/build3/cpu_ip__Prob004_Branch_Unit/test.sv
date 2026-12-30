`timescale 1ns/1ps
module tb;
  reg  [8:0]  Cur_PC;
  reg  [31:0] Imm;
  reg         JalrSel, Branch;
  reg  [31:0] AluResult;
  wire [31:0] PC_Imm_r, PC_Four_r, BrPC_r;
  wire        PcSel_r;
  wire [31:0] PC_Imm_d, PC_Four_d, BrPC_d;
  wire        PcSel_d;

  RefModule u_ref (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                   .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r), .BrPC(BrPC_r), .PcSel(PcSel_r));
  TopModule u_dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                   .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d), .BrPC(BrPC_d), .PcSel(PcSel_d));

  integer errors = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if ({PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r} !== {PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d}) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t pc=%h imm=%h j=%b b=%b alu=%h ref=%h/%h/%h/%b dut=%h/%h/%h/%b", $time, Cur_PC, Imm, JalrSel, Branch, AluResult,
                   PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r, PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d);
      end
    end
  endtask

  task automatic apply(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
    begin
      Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
      #1 check;
      #2 check;
      #1;
    end
  endtask

  reg [31:0] seed = 32'h600dc0de;
  function automatic [31:0] rnd32(input integer dummy);
    reg [31:0] x;
    begin
      x = $random(seed);
      case ($random(seed) & 7)
        0: rnd32 = x;
        1: rnd32 = x & $random(seed);
        2: rnd32 = x | $random(seed);
        3: rnd32 = {32{x[0]}} ^ (32'd1 << x[9:5]);
        4: rnd32 = {{23{x[8]}}, x[8:0]};
        5: rnd32 = ~{{23{x[8]}}, x[8:0]} + 32'd1;
        6: rnd32 = 32'd0 - {23'd0, x[8:0]};
        default: rnd32 = x;
      endcase
    end
  endfunction

  function automatic [31:0] rndb(input b);
    reg [31:0] x;
    begin
      x = rnd32(0);
      rndb = {x[31:1], b};
    end
  endfunction

  reg [31:0] corner [0:15];
  integer i, j, k, n, p;
  reg [31:0] a, im;
  reg [8:0] pcv;
  initial begin
    corner[0]  = 32'h0000_0000; corner[1]  = 32'h0000_0001; corner[2]  = 32'h0000_0004; corner[3]  = 32'h0000_01ff;
    corner[4]  = 32'h0000_0200; corner[5]  = 32'h7fff_ffff; corner[6]  = 32'h8000_0000; corner[7]  = 32'hffff_ffff;
    corner[8]  = 32'hffff_fffc; corner[9]  = 32'hffff_fe00; corner[10] = 32'hffff_fe01; corner[11] = 32'hffff_ffe0;
    corner[12] = 32'h5555_5555; corner[13] = 32'haaaa_aaaa; corner[14] = 32'h0000_0100; corner[15] = 32'hdead_beef;

    Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
    #5;
    // 1) all control combinations x AluResult[0] x corner Imm x corner AluResult x PC corners
    for (i = 0; i < 16; i = i + 1)
      for (j = 0; j < 16; j = j + 1)
        for (k = 0; k < 8; k = k + 1)
          for (p = 0; p < 6; p = p + 1) begin
            case (p)
              0: pcv = 9'd0;
              1: pcv = 9'd1;
              2: pcv = 9'h1ff;
              3: pcv = 9'h100;
              4: pcv = 9'h1fc;
              default: pcv = 9'h0aa;
            endcase
            apply(pcv, corner[i], k[1], k[0], corner[j] ^ {31'd0, k[2]});
          end

    // 2) every Cur_PC value with several Imm/AluResult patterns and every control combination
    for (p = 0; p < 512; p = p + 1)
      for (k = 0; k < 8; k = k + 1) begin
        apply(p[8:0], 32'h0000_0000, k[1], k[0], rndb(k[2]));
        apply(p[8:0], 32'hffff_ffff, k[1], k[0], rndb(k[2]));
        apply(p[8:0], 32'h8000_0000, k[1], k[0], rndb(~k[2]));
        apply(p[8:0], 32'h7fff_ffff, k[1], k[0], rndb(k[2]));
        apply(p[8:0], 32'd0 - {23'd0, p[8:0]}, k[1], k[0], rndb(k[2]));   // PC+Imm == 0
        apply(p[8:0], 32'd0 - {23'd0, p[8:0]} - 32'd4, k[1], k[0], rndb(k[2]));
        apply(p[8:0], rnd32(0), k[1], k[0], rnd32(0));
      end

    // 3) each Cur_PC bit individually / each Imm bit individually
    for (k = 0; k < 9; k = k + 1)
      for (n = 0; n < 8; n = n + 1) begin
        apply(9'd1 << k, 32'd0, n[1], n[0], {31'd0, n[2]});
        apply(9'd1 << k, 32'd1 << k, n[1], n[0], {31'd0, n[2]});
        apply(9'h1ff ^ (9'd1 << k), 32'hffff_ffff, n[1], n[0], {31'hffff_ffff, n[2]});
      end
    for (k = 0; k < 32; k = k + 1)
      for (n = 0; n < 8; n = n + 1) begin
        apply(9'h000, 32'd1 << k, n[1], n[0], 32'd1 << k | {31'd0, n[2]});
        apply(9'h1ff, 32'd1 << k, n[1], n[0], ~(32'd1 << k) & 32'hfffffffe | {31'd0, n[2]});
        apply(9'h055, ~(32'd1 << k), n[1], n[0], {31'd0, n[2]});
      end

    // 4) random
    for (n = 0; n < 30000; n = n + 1) begin
      a = rnd32(0); im = rnd32(0);
      apply($random(seed), im, $random(seed), $random(seed), a);
    end

    #10 $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
