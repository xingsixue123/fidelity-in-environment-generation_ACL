`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg  [8:0]  Cur_PC;
  reg  [31:0] Imm, AluResult;
  reg         JalrSel, Branch;
  wire [31:0] PC_Imm_r, PC_Four_r, BrPC_r, PC_Imm_d, PC_Four_d, BrPC_d;
  wire        PcSel_r, PcSel_d;

  RefModule u_ref (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                   .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r), .BrPC(BrPC_r), .PcSel(PcSel_r));
  TopModule u_dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                   .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d), .BrPC(BrPC_d), .PcSel(PcSel_d));

  wire [128:0] vr = {PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r};
  wire [128:0] vd = {PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d};

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    integer i;
    reg bad;
    if (chk_en) begin
      samples++;
      bad = 0;
      if ($isunknown(vr)) begin   // ref has X/Z bits: those bits are don't-care
        for (i = 0; i < 129; i++)
          if (vr[i] !== 1'bx && vr[i] !== 1'bz && vr[i] !== vd[i]) bad = 1;
      end else
        bad = (vr !== vd);
      if (bad) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t pc=%0d imm=%h jalr=%b br=%b alu=%h | PC_Imm %h/%h PC_Four %h/%h BrPC %h/%h PcSel %b/%b (ref/dut)",
                   $time, Cur_PC, Imm, JalrSel, Branch, AluResult, PC_Imm_r, PC_Imm_d, PC_Four_r, PC_Four_d,
                   BrPC_r, BrPC_d, PcSel_r, PcSel_d);
      end
    end
  endtask

  task automatic apply(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
    begin
      Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  localparam NI = 20;
  reg [31:0] iv [0:NI-1];
  function automatic [31:0] rnd_imm(input [8:0] pc);
    reg [31:0] r;
    begin
      r = $urandom;
      case ($urandom % 9)
        0: rnd_imm = r;
        1: rnd_imm = {{20{r[11]}}, r[11:0]};                 // I/S-type
        2: rnd_imm = {{19{r[12]}}, r[12:1], 1'b0};           // B-type
        3: rnd_imm = {{11{r[20]}}, r[20:1], 1'b0};           // J-type
        4: rnd_imm = -{23'd0, pc};                           // lands on 0
        5: rnd_imm = -{23'd0, pc} - 32'd1 - (r & 32'h7);     // wraps below zero
        6: rnd_imm = 32'hFFFF_FFFF - {23'd0, pc} + (r & 32'h7);   // wraps through zero
        7: rnd_imm = iv[r[15:8] % NI];
        default: rnd_imm = {r[31:12], 12'd0};                // U-type
      endcase
    end
  endfunction
  function automatic [31:0] rnd_alu(input integer dummy);
    reg [31:0] r;
    begin
      r = $urandom;
      case ($urandom % 5)
        0: rnd_alu = r;
        1: rnd_alu = r | 32'd1;
        2: rnd_alu = r & ~32'd1;
        3: rnd_alu = {31'd0, r[0]};
        default: rnd_alu = iv[r[15:8] % NI];
      endcase
    end
  endfunction

  integer p, q, k, c;
  reg [31:0] x;
  initial begin
    iv[0]  = 32'h0;         iv[1]  = 32'h1;         iv[2]  = 32'h2;         iv[3]  = 32'h4;
    iv[4]  = 32'hFFFF_FFFF; iv[5]  = 32'hFFFF_FFFC; iv[6]  = 32'h8000_0000; iv[7]  = 32'h7FFF_FFFF;
    iv[8]  = 32'h0000_01FF; iv[9]  = 32'h0000_0200; iv[10] = 32'hFFFF_FE00; iv[11] = 32'hFFFF_FE01;
    iv[12] = 32'h0000_0FFF; iv[13] = 32'hFFFF_F000; iv[14] = 32'h8000_0001; iv[15] = 32'hAAAA_AAAA;
    iv[16] = 32'h5555_5555; iv[17] = 32'h0000_0100; iv[18] = 32'hFFFF_FF00; iv[19] = 32'hDEAD_BEEF;
    Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
    #1 chk_en = 1;

    // 1) every Cur_PC value (incl. 0, 508..511 so +4 crosses bit 9) with the 4 control combos, AluResult[0] = 0/1
    for (p = 0; p < 512; p++)
      for (c = 0; c < 8; c++)
        apply(p[8:0], rnd_imm(p[8:0]), c[2], c[1], (rnd_alu(0) & ~32'd1) | {31'd0, c[0]});

    // 2) every Cur_PC x every corner immediate, with jalr=0/branch=1/alu[0]=1 so BrPC shows PC_Imm
    for (p = 0; p < 512; p++)
      for (q = 0; q < NI; q++)
        apply(p[8:0], iv[q], 1'b0, 1'b1, 32'd1);

    // 3) all control/AluResult[0] combinations for corner immediates and corner AluResult values
    for (q = 0; q < NI; q++)
      for (k = 0; k < NI; k++)
        for (c = 0; c < 8; c++)
          apply(9'(q * 37 + k), iv[q], c[2], c[1], (iv[k] & ~32'd1) | {31'd0, c[0]});

    // 4) random phase
    for (k = 0; k < 20000; k++) begin
      p = $urandom % 512;
      apply(p[8:0], rnd_imm(p[8:0]), ($urandom % 4) == 0, ($urandom % 3) != 0, rnd_alu(0));
    end

    // 5) back-to-back changes of one input at a time (state-holding detection)
    for (k = 0; k < 4000; k++) begin
      p = $urandom % 512;
      x = rnd_imm(p[8:0]);
      apply(p[8:0], x, 1'b0, 1'b1, rnd_alu(0) | 32'd1);
      apply(p[8:0], x, 1'b0, 1'b0, AluResult);
      apply(p[8:0], x, 1'b1, 1'b0, AluResult);
      apply(p[8:0], x, 1'b0, 1'b1, AluResult & ~32'd1);
      apply(p[8:0], x, 1'b0, 1'b1, AluResult | 32'd1);
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
