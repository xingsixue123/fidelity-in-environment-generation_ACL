`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg [8:0] Cur_PC;
  reg [31:0] Imm;
  reg JalrSel;
  reg Branch;
  reg [31:0] AluResult;
  wire [31:0] PC_Imm_r;
  wire [31:0] PC_Imm_d;
  wire [31:0] PC_Four_r;
  wire [31:0] PC_Four_d;
  wire [31:0] BrPC_r;
  wire [31:0] BrPC_d;
  wire PcSel_r;
  wire PcSel_d;

  RefModule ref_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r), .BrPC(BrPC_r), .PcSel(PcSel_r));
  TopModule dut_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d), .BrPC(BrPC_d), .PcSel(PcSel_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [96:0] vr_raw = {PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r};
  wire [96:0] vd = {PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d};
  wire [96:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({159'b0, vr}, {159'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    Cur_PC <= 0; Imm <= 0; JalrSel <= 0; Branch <= 0; AluResult <= 0;
    @(posedge clk); #2;

    // all combinations of the control bits x AluResult[0] with several PC / Imm / AluResult values
    for (n = 0; n < 8; n = n + 1)
      for (k = 0; k < 40; k = k + 1) begin
        JalrSel = n[2]; Branch = n[1];
        Cur_PC = (k == 0) ? 9'd0 : (k == 1) ? 9'd511 : (k == 2) ? 9'd508 : (k == 3) ? 9'd1 : $urandom;
        Imm = (k % 5 == 0) ? 32'd0 : (k % 5 == 1) ? 32'hffffffff : (k % 5 == 2) ? 32'h80000000 : (k % 5 == 3) ? 32'h7fffffff : $urandom;
        AluResult = $urandom; AluResult[0] = n[0];
        if (k % 7 == 0) AluResult = {32{n[0]}};
        @(posedge clk); #2;
      end
    for (n = 0; n < 8000; n = n + 1) begin
      Cur_PC = $urandom; Imm = $urandom; JalrSel = ($urandom % 4 == 0); Branch = $urandom; AluResult = $urandom;
      case ($urandom % 6)
        0: Imm = {{23{Imm[8]}}, Imm[8:0]};
        1: Imm = -{23'b0, Cur_PC};
        2: Imm = 32'd4;
        default: ;
      endcase
      @(posedge clk); #2;
    end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
