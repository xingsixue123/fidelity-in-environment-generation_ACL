`timescale 1ns/1ps
module tb;

  reg [8:0] Cur_PC;
  reg [31:0] Imm;
  reg JalrSel;
  reg Branch;
  reg [31:0] AluResult;
  wire [31:0] PC_Imm_ref, PC_Imm_dut;
  wire [31:0] PC_Four_ref, PC_Four_dut;
  wire [31:0] BrPC_ref, BrPC_dut;
  wire PcSel_ref, PcSel_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref} !== {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref}, {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut});
      end
    end
  endtask

  RefModule ref_module (
      .Cur_PC(Cur_PC),
      .Imm(Imm),
      .JalrSel(JalrSel),
      .Branch(Branch),
      .AluResult(AluResult),
      .PC_Imm(PC_Imm_ref),
      .PC_Four(PC_Four_ref),
      .BrPC(BrPC_ref),
      .PcSel(PcSel_ref)
  );
  TopModule dut (
      .Cur_PC(Cur_PC),
      .Imm(Imm),
      .JalrSel(JalrSel),
      .Branch(Branch),
      .AluResult(AluResult),
      .PC_Imm(PC_Imm_dut),
      .PC_Four(PC_Four_dut),
      .BrPC(BrPC_dut),
      .PcSel(PcSel_dut)
  );

  initial begin
    Cur_PC = 0;
    Imm = 0;
    JalrSel = 0;
    Branch = 0;
    AluResult = 0;
    begin : stim_blk
      integer i, j, k;
      for (i = 0; i < 2; i = i + 1) begin
        for (j = 0; j < 2; j = j + 1) begin
          for (k = 0; k < 2; k = k + 1) begin
            JalrSel = i[0];
            Branch = j[0];
            AluResult = $urandom;
            AluResult[0] = k[0];
            Cur_PC = $urandom;
            Imm = $urandom;
            #1; check;
            Cur_PC = 9'h1ff;
            Imm = 32'hffffffff;
            #1; check;
            Cur_PC = 9'h000;
            Imm = 32'h00000004;
            #1; check;
          end
        end
      end
      repeat (400) begin
        Cur_PC = $urandom;
        Imm = $urandom;
        JalrSel = $urandom;
        Branch = $urandom;
        AluResult = $urandom;
        #1; check;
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
