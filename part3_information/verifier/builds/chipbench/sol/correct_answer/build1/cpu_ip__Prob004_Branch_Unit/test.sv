`timescale 1ns/1ps
module tb;
  reg [8:0] Cur_PC;
  reg [31:0] Imm;
  reg  JalrSel;
  reg  Branch;
  reg [31:0] AluResult;
  wire [31:0] ref_PC_Imm, dut_PC_Imm;
  wire [31:0] ref_PC_Four, dut_PC_Four;
  wire [31:0] ref_BrPC, dut_BrPC;
  wire  ref_PcSel, dut_PcSel;
  RefModule ref_u (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(ref_PC_Imm), .PC_Four(ref_PC_Four), .BrPC(ref_BrPC), .PcSel(ref_PcSel));
  TopModule dut_u (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(dut_PC_Imm), .PC_Four(dut_PC_Four), .BrPC(dut_BrPC), .PcSel(dut_PcSel));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_PC_Imm !== dut_PC_Imm) || (ref_PC_Four !== dut_PC_Four) || (ref_BrPC !== dut_BrPC) || (ref_PcSel !== dut_PcSel)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial Cur_PC=0;
  initial Imm=0;
  initial JalrSel=0;
  initial Branch=0;
  initial AluResult=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<500;i=i+1) begin
      Cur_PC=$urandom;
      Imm=$urandom;
      JalrSel=$urandom;
      Branch=$urandom;
      AluResult=$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
