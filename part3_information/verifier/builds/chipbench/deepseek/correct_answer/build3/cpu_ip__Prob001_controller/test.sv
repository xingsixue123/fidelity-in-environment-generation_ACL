`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [6:0] Opcode;
  wire ALUSrc_ref;
  wire ALUSrc_dut;
  wire MemtoReg_ref;
  wire MemtoReg_dut;
  wire RegWrite_ref;
  wire RegWrite_dut;
  wire MemRead_ref;
  wire MemRead_dut;
  wire MemWrite_ref;
  wire MemWrite_dut;
  wire [1:0] ALUOp_ref;
  wire [1:0] ALUOp_dut;
  wire Branch_ref;
  wire Branch_dut;
  wire JalrSel_ref;
  wire JalrSel_dut;
  wire [1:0] RWSel_ref;
  wire [1:0] RWSel_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [10:0] ref_vec = {ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref};
  wire [10:0] dut_vec = {ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut};

  RefModule r (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
  TopModule d (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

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
    Opcode = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 128; i = i + 1) begin
      Opcode = i;
      @(negedge clk);
    end

    repeat (160) begin
      Opcode = $urandom;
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
