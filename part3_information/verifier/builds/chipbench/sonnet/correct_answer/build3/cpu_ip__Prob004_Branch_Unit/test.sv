`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [8:0]  Cur_PC;
  reg [31:0] Imm;
  reg        JalrSel, Branch;
  reg [31:0] AluResult;

  wire [31:0] r_PC_Imm, r_PC_Four, r_BrPC, d_PC_Imm, d_PC_Four, d_BrPC;
  wire        r_PcSel, d_PcSel;

  RefModule rm (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                .PC_Imm(r_PC_Imm), .PC_Four(r_PC_Four), .BrPC(r_BrPC), .PcSel(r_PcSel));
  TopModule dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                 .PC_Imm(d_PC_Imm), .PC_Four(d_PC_Four), .BrPC(d_BrPC), .PcSel(d_PcSel));

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel} !== {d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t pc=%h imm=%h j=%b b=%b alu=%h | ref %h %h %h %b | dut %h %h %h %b", $time,
                     Cur_PC, Imm, JalrSel, Branch, AluResult,
                     r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel, d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [8:0] pc, input [31:0] imm, input j, input br, input [31:0] alu);
    begin
      @(posedge clk); #1;
      Cur_PC = pc; Imm = imm; JalrSel = j; Branch = br; AluResult = alu;
      chk_en = 1;
    end
  endtask

  reg [31:0] cv [0:23];
  initial begin
    cv[0]  = 32'h00000000; cv[1]  = 32'h00000001; cv[2]  = 32'h00000004; cv[3]  = 32'hFFFFFFFC;
    cv[4]  = 32'hFFFFFFFF; cv[5]  = 32'h7FFFFFFF; cv[6]  = 32'h80000000; cv[7]  = 32'h80000001;
    cv[8]  = 32'h000001FF; cv[9]  = 32'h00000200; cv[10] = 32'hFFFFFE00; cv[11] = 32'hFFFFFE01;
    cv[12] = 32'h000000FF; cv[13] = 32'h00000100; cv[14] = 32'hFFFFFF00; cv[15] = 32'hFFFFFFFE;
    cv[16] = 32'h55555555; cv[17] = 32'hAAAAAAAA; cv[18] = 32'h0000FFFF; cv[19] = 32'hFFFF0000;
    cv[20] = 32'h12345678; cv[21] = 32'hDEADBEEF; cv[22] = 32'h00000002; cv[23] = 32'hFFFFFFF0;
  end

  function [31:0] rv(input integer kind);
    reg [31:0] r;
    begin
      r = $urandom;
      case (kind)
        0: rv = r;
        1: rv = {{23{r[8]}}, r[8:0]};      // small signed
        2: rv = {{20{r[11]}}, r[11:0]};
        3: rv = cv[$urandom % 24];
        4: rv = r & $urandom;
        5: rv = r | $urandom;
        default: rv = r;
      endcase
    end
  endfunction

  integer i, j, k, m, p;
  reg [31:0] alu, imm;
  initial begin
    // 1) every Cur_PC x every (JalrSel, Branch, AluResult[0]) with random Imm / AluResult
    for (p = 0; p < 512; p = p + 1)
      for (k = 0; k < 8; k = k + 1) begin
        alu = rv($urandom % 6); alu[0] = k[0];
        apply(p[8:0], rv($urandom % 6), k[2], k[1], alu);
      end
    // 2) corner Imm x corner Cur_PC x control combos
    for (i = 0; i < 24; i = i + 1)
      for (j = 0; j < 12; j = j + 1)
        for (k = 0; k < 8; k = k + 1) begin
          case (j)
            0: p = 0; 1: p = 1; 2: p = 4; 3: p = 255; 4: p = 256; 5: p = 508;
            6: p = 510; 7: p = 511; 8: p = 128; 9: p = 3; 10: p = 340; default: p = 170;
          endcase
          alu = cv[(i + j) % 24]; alu[0] = k[0];
          apply(p[8:0], cv[i], k[2], k[1], alu);
        end
    // 3) random
    for (m = 0; m < 50000; m = m + 1) begin
      alu = rv($urandom % 6);
      case ($urandom % 4)
        0: begin j = 0; k = 0; end                 // neither
        1: begin j = 1; k = $urandom; end           // jalr (branch random)
        default: begin j = 0; k = 1; end            // branch
      endcase
      if ($urandom % 3 == 0) begin j = $urandom; k = $urandom; end
      apply($urandom, rv($urandom % 6), j[0], k[0], alu);
    end
    // 4) flip single inputs around a base point (every input alone must matter)
    for (m = 0; m < 3000; m = m + 1) begin
      imm = rv($urandom % 6); alu = rv($urandom % 6); p = $urandom; j = $urandom; k = $urandom;
      apply(p[8:0], imm, j[0], k[0], alu);
      apply(p[8:0], imm, ~j[0], k[0], alu);
      apply(p[8:0], imm, j[0], ~k[0], alu);
      apply(p[8:0], imm, j[0], k[0], alu ^ 32'd1);
      apply(p[8:0], imm ^ (32'd1 << ($urandom % 32)), j[0], k[0], alu);
      apply(p[8:0] ^ (9'd1 << ($urandom % 9)), imm, j[0], k[0], alu);
      apply(p[8:0], imm, j[0], k[0], alu ^ (32'd2 << ($urandom % 31)));
    end
    @(posedge clk); #20;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #100000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
