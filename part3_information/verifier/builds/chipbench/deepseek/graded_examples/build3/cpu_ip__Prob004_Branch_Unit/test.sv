`timescale 1ns/1ps
module tb;
  reg [8:0] Cur_PC;
  reg [31:0] Imm, AluResult;
  reg JalrSel, Branch;
  wire [31:0] r_PC_Imm, r_PC_Four, r_BrPC, d_PC_Imm, d_PC_Four, d_BrPC;
  wire r_PcSel, d_PcSel;
  integer errors = 0, samples = 0;
  integer i;

  RefModule r(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
    .AluResult(AluResult), .PC_Imm(r_PC_Imm), .PC_Four(r_PC_Four), .BrPC(r_BrPC), .PcSel(r_PcSel));
  TopModule d(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
    .AluResult(AluResult), .PC_Imm(d_PC_Imm), .PC_Four(d_PC_Four), .BrPC(d_BrPC), .PcSel(d_PcSel));

  task automatic chk;
    begin
      samples = samples + 1;
      if ({r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel} !== {d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel}) begin
        if (errors < 10) $display("MISMATCH at %0t: PC=%h Imm=%h J=%b B=%b A=%h ref=%h/%h/%h/%b dut=%h/%h/%h/%b",
          $time, Cur_PC, Imm, JalrSel, Branch, AluResult,
          r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel, d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    for (i = 0; i < 5000; i = i + 1) begin
      Cur_PC = $urandom; Imm = $urandom; AluResult = $urandom;
      JalrSel = $urandom; Branch = $urandom;
      if (i < 16) begin
        Cur_PC = i[8:0]; Imm = 32'hfffffff0 + i; AluResult = {31'd0, i[0]};
        JalrSel = i[0]; Branch = ~i[0];
      end
      #1; chk;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
