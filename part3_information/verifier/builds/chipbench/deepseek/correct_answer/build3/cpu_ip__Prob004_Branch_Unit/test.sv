`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [8:0] Cur_PC;
  reg [31:0] Imm;
  reg JalrSel;
  reg Branch;
  reg [31:0] AluResult;
  wire [31:0] PC_Imm_ref;
  wire [31:0] PC_Imm_dut;
  wire [31:0] PC_Four_ref;
  wire [31:0] PC_Four_dut;
  wire [31:0] BrPC_ref;
  wire [31:0] BrPC_dut;
  wire PcSel_ref;
  wire PcSel_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [96:0] ref_vec = {PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref};
  wire [96:0] dut_vec = {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut};

  RefModule r (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
  TopModule d (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    Cur_PC = 0;
    Imm = 0;
    JalrSel = 0;
    Branch = 0;
    AluResult = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 16; i = i + 1) begin
      Cur_PC = i * 7; Imm = 32'hfffffff0 + i; JalrSel = i[0]; Branch = i[1];
      AluResult = (i[2] ? 32'h12345678 : 32'h12345670); @(negedge clk);
      AluResult[0] = i[3]; @(negedge clk);
    end

    repeat (800) begin
      Cur_PC = $urandom;
      Imm = $urandom;
      JalrSel = $urandom;
      Branch = $urandom;
      AluResult = $urandom;
      @(negedge clk);
    end
    @(negedge clk); #1 checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
